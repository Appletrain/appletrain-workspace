"""Build a complete, traceable snapshot of the active public mods."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

from build_order import build_order
from release_plan import digest, inventory, read_json, require_full

DIST = Path("dist")
PLAN = Path("build/sources.json")


def trigger(modules, payload):
    mod = next((m for m in modules if m["id"] == payload.get("mod_id")), None)
    if (not mod or payload.get("repo") != mod["repo"]
            or payload.get("ref") != "refs/heads/" + mod.get("branch", "main")
            or not re.fullmatch("[0-9a-f]{40}", payload.get("sha", ""))):
        raise ValueError("Dispatch must identify a manifest repository, default branch and commit")
    return mod["id"], payload["sha"]


def ready(modules):
    # GitHub returns 404 for private repositories to the workspace's read-only token.
    missing = []
    for mod in modules:
        result = subprocess.run(["gh", "api", "repos/" + mod["repo"], "--jq", ".visibility"],
                                text=True, capture_output=True)
        if result.returncode and "HTTP 404" not in result.stderr:
            raise RuntimeError(result.stderr)
        if result.stdout.strip() != "public":
            missing.append(mod["id"])
    if missing:
        message = "Release pending. These modules are not publicly accessible: " + ", ".join(missing)
        print("::warning::" + message)
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
            print(message, file=out)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        print("ready=" + ("false" if missing else "true"), file=out)


def use_official_gradle_distribution(root):
    # The Aliyun mirror returns HTTP 403 to GitHub-hosted runners. Preserve
    # the distribution filename, checksum and original properties formatting.
    properties = root / "gradle/wrapper/gradle-wrapper.properties"
    if not properties.is_file() or not properties.resolve().is_relative_to(root.resolve()):
        return
    original = properties.read_bytes()
    updated = re.sub(
        rb"(?m)^([ \t]*distributionUrl[ \t]*=[ \t]*https\\?://)mirrors\.aliyun\.com/macports/distfiles/gradle/",
        rb"\1services.gradle.org/distributions/", original)
    if updated != original:
        properties.write_bytes(updated)


def checkout(modules):
    selected = sha = None
    if os.environ["GITHUB_EVENT_NAME"] == "repository_dispatch":
        selected, sha = trigger(modules, read_json(Path(os.environ["GITHUB_EVENT_PATH"]))["client_payload"])
    sources = {}
    for mod in modules:
        path, name = mod["dir"], mod["id"]
        # Check reachability even when another push has advanced the default branch.
        flags = ["--filter=blob:none"] if name == selected else ["--depth=1"]
        subprocess.run(["git", "clone", "--single-branch", "--no-checkout", "--no-tags", *flags,
                        "--branch", mod.get("branch", "main"), "https://github.com/" + mod["repo"] + ".git",
                        path], check=True)
        git = ["git", "-C", path]
        if name == selected:
            subprocess.run([*git, "merge-base", "--is-ancestor", sha, "HEAD"], check=True)
        subprocess.run([*git, "checkout", "--detach", sha if name == selected else "HEAD"], check=True)
        sources[name] = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
        if os.environ.get("GITHUB_ACTIONS") == "true":
            use_official_gradle_distribution(Path(path))
    PLAN.parent.mkdir(exist_ok=True)
    PLAN.write_text(json.dumps(sources, indent=2) + "\n", encoding="utf-8")


def build(modules):
    for mod in modules:
        name = mod["id"]
        print(f"Building {name} (L{mod['layer']})", flush=True)
        subprocess.run([sys.executable, "scripts/check_mixin_ratchet.py", "--strict", "--mod", name], check=True)
        (Path(mod["dir"]) / "gradlew").chmod(0o755)
        tasks = ["build", "publishToMavenLocal"] if mod.get("maven") else ["build"]
        subprocess.run(["./gradlew", *tasks, "--no-daemon", "-Ponline",
                        "-I", str(Path("scripts/compile-isolation.init.gradle").resolve())],
                       cwd=mod["dir"], check=True)
        if mod.get("maven") and mod["layer"] <= 3:
            subprocess.run([sys.executable, "scripts/purge_loom_cache.py", "--workspace", ".",
                            "--published", name], check=True)


def package(modules):
    sources = read_json(PLAN)
    report = inventory(DIST, modules, read_json(Path("workspace.presets.json")))
    require_full(report, local=True)
    if sources.keys() != report["mods"].keys():
        raise ValueError("Source commits and verified module set differ")
    files = []
    lines = [f"自动构建，共 {len(modules)} 个模组。已通过工作区校验，未进行游戏内验收。",
             "下载 `Appletrain-mods.zip` 获取整套 JAR，也可以单独下载。", "",
             f"总仓提交 `{os.environ['GITHUB_SHA']}`"]
    if os.environ.get("GITHUB_RUN_ID"):
        lines.append(f"[构建记录](https://github.com/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']})")
    lines.extend(["", "| 模组 | 版本 | 源码 | JAR |", "|---|---|---|---|"])
    for mod in modules:
        name = mod["id"]
        item = report["mods"][name]
        sha = sources[name]
        jar = DIST / item["jar"]
        if not re.fullmatch("[0-9a-f]{40}", sha) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*\.jar", jar.name):
            raise ValueError(f"Invalid release entry for {name}")
        files.append(jar)
        lines.append(f"| {name} | {item['version']} | [{sha[:10]}](https://github.com/{mod['repo']}/commit/{sha}) | `{jar.name}` |")
    archive = DIST / "Appletrain-mods.zip"
    with ZipFile(archive, "w") as bundle:
        for jar in files:
            bundle.write(jar, jar.name)
    (DIST / "SHA256SUMS.txt").write_text("".join(f"{digest(f)}  {f.name}\n" for f in [*files, archive]), encoding="ascii")
    (DIST / "release-notes.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    commands = {"ready": ready, "checkout": checkout, "build": build, "package": package}
    commands[sys.argv[1]](build_order(read_json(Path("workspace.manifest.json"))))
