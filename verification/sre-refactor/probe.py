"""Build a single test role in a disposable workspace with only a pinned upstream Maven snapshot."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
TASK = ROOT / "docs/Appletrain-SRE-Refactor-20261220/sre-refactor-20261220"
UPSTREAM = ("star-rail-express", "habitrain-core")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def late_observer(project):
    """G02 supplemental control. Change only namespace strings in a disposable A source copy."""
    source = project / "src/main"
    for filename in ("Observer.java", "ObserverClient.java"):
        path = source / "java/probe/a" / filename
        text = path.read_text(encoding="utf-8")
        for value in ("probe_a", "probe_a:mark", "skill.probe_a.mark", "hud.probe_a.progress", "hud.probe_a.remaining"):
            text = text.replace(f'"{value}"', '"' + value.replace("probe_a", "probe_z") + '"')
        if "probe_a" in text:
            raise ValueError("Unexpected namespace reference in " + filename)
        path.write_text(text, encoding="utf-8")
    assets = source / "resources"
    for path in sorted(assets.rglob("*.json")):
        text = path.read_text(encoding="utf-8").replace("probe_a", "probe_z")
        json.loads(text)
        path.write_text(text, encoding="utf-8")
    for side in ("data", "assets"):
        (assets / side / "probe_a").rename(assets / side / "probe_z")


def verify(args):
    jars = args.freeze / "jars"
    snapshot = args.freeze / "upstream.json"
    subprocess.run([sys.executable, "-B", TASK / "tools/freeze.py", "verify", snapshot, "--workspace", args.workspace,
                    "--artifacts", jars], check=True)
    modules = json.loads((args.workspace / "workspace.manifest.json").read_bytes())["mods"]
    sources = [next(m for m in modules if m["id"] == key) for key in UPSTREAM]
    for mod, label in zip(sources, ("sre", "core")):
        group, artifact, version = mod["maven"].split(":")
        repo = args.freeze / "maven" / group.replace(".", "/") / artifact / version
        for extra in ("", "-api", "-role-api") if label == "sre" else ("", "-api"):
            expected = sha(jars / (label + extra + ".jar"))
            name = f"{artifact}-{version}{extra}.jar"
            if sha(repo / name) != expected or (not extra and sha(args.workspace / "dist" / name) != expected):
                raise ValueError("Maven or dist differs from freeze " + name)
    return sources


def prepare(args, modules):
    dest = args.out
    dest.mkdir(parents=True)
    core = args.workspace / "mods/habitrain-core"
    for path in ("gradlew", "gradlew.bat"):
        shutil.copy2(core / path, dest / path)
    shutil.copytree(core / "gradle/wrapper", dest / "gradle/wrapper")
    shutil.copytree(args.workspace / "shared-libs", dest / "shared-libs")
    shutil.copytree(ROOT / "verification/role-v3", dest / "verification/role-v3")
    (dest / "scripts").mkdir()
    for path in (ROOT / "scripts/compile-isolation.init.gradle", HERE / "paths.init.gradle"):
        shutil.copy2(path, dest / "scripts")
    module = "probe-" + args.author
    rel = "verification/" + module
    source = args.source or (ROOT / rel)
    (dest / rel).mkdir()
    for name in ("build.gradle", "settings.gradle", "gradle.properties"):
        if (source / name).is_file():
            shutil.copy2(source / name, dest / rel / name)
    shutil.copytree(source / "src", dest / rel / "src")
    if args.late_observer:
        late_observer(dest / rel)
    modules.append({"id": module, "mod_id": "probe_z" if args.late_observer else "probe_" + args.author,
                    "layer": 4 if args.author == "a" else 3,
                    "dir": rel, "depends_on": list(UPSTREAM)})
    (dest / "workspace.manifest.json").write_text(json.dumps({"mods": modules}))
    return dest / rel


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("author", choices=["a", "b"])
    parser.add_argument("out", type=Path)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--late-observer", action="store_true", help="Extra G02 control under the probe_z namespace")
    args = parser.parse_args()
    if args.late_observer and (args.author != "a" or args.source):
        parser.error("--late-observer is only valid for the repository observer")
    project = prepare(args, verify(args))
    wrapper = "gradlew.bat" if os.name == "nt" else "gradlew"
    cmd = [(args.out / wrapper).resolve(), "-p", project.relative_to(args.out), "build", "roleV3BoundaryTest",
           "probePaths", "--no-daemon", "--offline", "--max-workers=1", "--console=plain",
           "-I", (args.out / "scripts/compile-isolation.init.gradle").resolve(),
           "-I", (args.out / "scripts/paths.init.gradle").resolve(),
           "-Dmaven.repo.local=" + str((args.freeze / "maven").resolve())]
    try:
        subprocess.run(cmd, cwd=args.out, check=True)
    finally:
        verify(args)
    report = json.loads((project / "build/reports/probe-paths.json").read_bytes())
    expected = {"star_rail_express-5.1.0-api", "star_rail_express-5.1.0-role-api", "habitrain_core-2.2.0-api"}
    for key in ("compile", "runtime"):
        resolved = [entry["name"] for entry in report[key]
                    if entry["name"].startswith(("star_rail_express-", "habitrain_core-"))]
        labels = {"-".join(f.removesuffix(".jar").split("-")[:1] + f.removesuffix(".jar").split("-")[2:])
                  for f in resolved}
        print(key, resolved)
        if key == "compile" and (len(resolved) != 3 or labels != expected):
            raise ValueError("Unrecognized compile inputs")
        if key == "runtime" and (len(resolved) != 2 or any(f.endswith("-api.jar") for f in resolved)):
            raise ValueError("Unexpected runtime inputs")
    cases = [case for xml in (project / "build/test-results/roleV3BoundaryTest").glob("*.xml")
             for case in ET.parse(xml).findall(".//testcase")]
    if not cases or any(c.find(tag) is not None for c in cases for tag in ("failure", "error", "skipped")):
        raise ValueError("Missing or failed production boundary tests")
    print("Boundary tests", len(cases))
    jar, = (project / "build/libs").glob("*.jar")
    print(jar.name, sha(jar))


if __name__ == "__main__":
    main()
