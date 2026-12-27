"""Load the release artifacts through a dedicated Knot runtime using locally cached dependencies."""

import json
import os
from pathlib import Path
import shutil
import subprocess
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = Path(os.environ.get("GRADLE_USER_HOME", Path.home() / ".gradle")).resolve() / "caches"
WORK = ROOT / "build/closeout/production"


def dependency(group, artifact, version):
    base = CACHE / "modules-2/files-2.1" / group / artifact / version
    results = [j for j in base.glob("*/*.jar") if not j.name.endswith(("-sources.jar", "-javadoc.jar"))]
    if len(results) != 1:
        raise ValueError(f"Expected one cached {group}:{artifact}:{version}, found {results}")
    return results[0]


def classpath(work=WORK):
    loom = CACHE / "fabric-loom/1.21.1"
    loader = dependency("net.fabricmc", "fabric-loader", "0.18.2")
    paths = [work, loader, dependency("net.fabricmc", "intermediary", "1.21.1")]
    with ZipFile(loader) as jar:
        for lib in json.loads(jar.read("fabric-installer.json"))["libraries"]["common"]:
            paths.append(dependency(*lib["name"].split(":")))
    paths.extend(dependency("com.electronwill.night-config", n, "3.8.1") for n in ("core", "toml"))
    paths.append(loom / "minecraft-extracted_server.jar")
    lib = work / "lib"
    lib.mkdir(exist_ok=True)
    with ZipFile(loom / "minecraft-server.jar") as jar:
        for name in jar.namelist():
            if name.startswith("META-INF/libraries/") and name.endswith(".jar"):
                path = lib / Path(name).name
                path.write_bytes(jar.read(name))
                paths.append(path)
    return os.pathsep.join(map(str, paths))


def dedicated_mixins(path):
    with ZipFile(path) as jar:
        for mixin in json.loads(jar.read("fabric.mod.json")).get("mixins", []):
            if isinstance(mixin, dict):
                if mixin.get("environment") == "client":
                    continue
                mixin = mixin["config"]
            cfg = json.loads(jar.read(mixin))
            for relative in cfg.get("mixins", []) + cfg.get("server", []):
                yield path.name + "|" + (cfg["package"] + "." + relative).replace(".", "/")


def server_dependencies():
    artifacts = [
        dependency("net.fabricmc.fabric-api", "fabric-api", "0.116.13+1.21.1"),
        dependency("dev.upcraft.datasync", "datasync-minecraft-1.21.1-fabric", "0.10.2"),
        dependency("me.shedaniel.cloth", "cloth-config-fabric", "15.0.140"),
    ]
    for part in ("base", "entity", "scoreboard", "world"):
        artifacts.append(dependency("org.ladysnake.cardinal-components-api", "cardinal-components-" + part, "6.1.3"))
    for prefix in ("architectury-", "exposure-", "ForgeConfigAPIPort-", "ratatouille-", "sre-lib-",
                   "voicechat-", "wathe-", "geckolib-"):
        matches = list((ROOT / "shared-libs").glob(prefix + "*.jar"))
        if len(matches) != 1:
            raise ValueError(f"Check shared-libs for {prefix}*.jar: {matches}")
        artifacts.extend(matches)
    return artifacts


def main():
    subprocess.run([os.sys.executable, "-B", "scripts/verify_workspace.py"], cwd=ROOT, check=True)
    WORK.mkdir(parents=True, exist_ok=True)
    artifacts = server_dependencies()
    dist = sorted((ROOT / "dist").glob("*.jar"))
    mods = WORK / "mods"
    for previous in (mods, WORK / ".mixin.out"):
        if previous.exists():
            shutil.rmtree(previous)
    mods.mkdir()
    for artifact in artifacts + dist:
        shutil.copy2(artifact, mods / artifact.name)
    names = [name for jar in dist for name in dedicated_mixins(jar)]
    (WORK / "mixins.list").write_text("\n".join(names), encoding="utf-8")
    cp = classpath()
    subprocess.run(["javac", "-proc:none", "-cp", cp, "-d", str(WORK), str(HERE / "ExpandedSmoke.java")],
                   cwd=WORK, check=True)
    subprocess.run(["java", "-Xmx2G", "-Dmixin.debug.export=true", "-Dmixin.debug.export.decompile=false",
                    "-cp", cp, "ExpandedSmoke"], cwd=WORK, check=True)


if __name__ == "__main__":
    main()
