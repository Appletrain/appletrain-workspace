"""Compile a narrow consumer against named SRE headers and mapped Minecraft only."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from zipfile import BadZipFile, ZipFile


HERE = Path(__file__).resolve().parent
SRE = "io.wifi.starrailexpress."
WINNER = SRE + "game.WinnerIds"
OFFER = SRE + "shop.OfferKey"
PAYLOAD = SRE + "network.original.StoreOfferBuyPayload"
PUBLIC = {
    WINNER: {"public static java.lang.String translationKey(java.lang.String, java.lang.String);"},
    OFFER: {"public net.minecraft.resources.ResourceLocation role();", "public java.lang.String id();"},
    PAYLOAD: {f"public {OFFER} key();", "public static final net.minecraft.network.codec.StreamCodec"
              f"<net.minecraft.network.FriendlyByteBuf, {PAYLOAD}> CODEC;"},
}
HIDDEN = {"method": ["bind", "canonical", "resolve", "cooldown", "receive", "displayedPrice", "token"],
          "constructor": ["OfferKey", "StoreOfferBuyPayload"], "variable": ["ID"]}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def one(paths, label):
    files = list(paths)
    require(len(files) == 1, f"Expected one {label}, found {len(files)}")
    return files[0]


def classes(jar):
    with ZipFile(jar) as archive:
        names = set(archive.namelist())
        require("fabric.mod.json" not in names, f"Runtime mod on compiler path: {jar.name}")
        if "META-INF/MANIFEST.MF" in names:
            require(b"class-path:" not in archive.read("META-INF/MANIFEST.MF").lower(),
                    f"Unexpected transitive class path in {jar.name}")
        return {entry[:-6].replace("/", ".") for entry in names if entry.endswith(".class")}


def inputs(root, consumer):
    module = root / "mods/star-rail-express"
    raw = sorted((module / "build/libs").glob("*-api-raw.jar"))
    require(len(raw) == 2 and sum(p.name.endswith("-role-api-raw.jar") for p in raw) == 1,
            "Expected one named :api and one named :role-api classifier")
    names = classes(raw[0]) | classes(raw[1])
    require({SRE + "api.SRERole", SRE + "contract.match.GameLifecycleEvents"} <= names
            and SRE + "SRE" not in names, "Missing contracts or implementation included")
    if consumer:
        loom = root / "mods/habitrain-core/.gradle/loom-cache/remapped_mods/remapped/org/agmas"
        headers = sorted(loom.glob("star_rail_express-*/*/*-api.jar"))
        # Loom may put both classifiers' declarations into a single named archive.
        require(len(headers) == 2 and (classes(headers[0]) | classes(headers[1])) == names,
                "Core's remapped pair does not reproduce the named header inventory")
    else:
        headers = raw
    mc = one((module / ".gradle/loom-cache/minecraftMaven").rglob("minecraft-merged-*.jar"), "named Minecraft")
    vanilla = classes(mc)
    require("net.minecraft.network.codec.StreamCodec" in vanilla
            and not any(n.startswith(SRE) for n in vanilla), "Expected mapped Minecraft without SRE classes")
    return [*headers, mc], names


def inspect(path):
    cmd = ["javap", "-J-Duser.language=en", "-public", "-classpath", path, *PUBLIC]
    result = subprocess.run(cmd, text=True, capture_output=True, timeout=30)
    require(result.returncode == 0, result.stderr)
    for name, expected in PUBLIC.items():
        block = re.search(r"public final class " + re.escape(name) + r"[^\n]*\{([^}]*)}", result.stdout)
        actual = {line.strip() for line in block[1].splitlines() if line.strip()} if block else set()
        require(actual == expected, f"Unexpected public declarations for {name}: {sorted(actual ^ expected)}")


def check(root, consumer, missing):
    jars, classes_on_path = inputs(root, consumer)
    path = os.pathsep.join(str(jar.resolve()) for jar in jars)
    report = {"sha256": {jar.name: digest(jar) for jar in jars}, "header_classes": len(classes_on_path)}
    with tempfile.TemporaryDirectory(prefix="sre-abi-") as tmp:
        out = Path(tmp)
        empty = out / "empty"
        empty.mkdir()
        cmd = ["javac", "-J-Xmx192m", "-J-XX:ActiveProcessorCount=1", "--release", "21",
               "-XDrawDiagnostics", "-Xlint:unchecked", "-Werror", "-proc:none", "-sourcepath", str(empty),
               "-classpath", path, "-d", tmp]
        positive = subprocess.run([*cmd, str(HERE / "QuoteAndWinnerProbe.java")], text=True,
                                  capture_output=True, timeout=60)
        if missing:
            require(not set(PUBLIC) & classes_on_path and positive.returncode == 1
                    and all(f"kindname.class, {name.rsplit('.', 1)[1]}," in positive.stderr for name in PUBLIC),
                    "Expected all three FR01 missing-type diagnostics")
            report["expected_missing"] = sorted(PUBLIC)
        else:
            require(positive.returncode == 0 and (out / "example/QuoteAndWinnerProbe.class").is_file(),
                    "Public consumer failed\n" + positive.stderr)
            inspect(path)
            negative = out / "ForbiddenMembers.java"
            negative.write_bytes((HERE / "ForbiddenMembers.java.in").read_bytes())
            bad = subprocess.run([*cmd, str(negative)], text=True, capture_output=True, timeout=60)
            diagnostics = re.findall(r"compiler\.err\.cant\.resolve\.location(?:\.args)?: "
                                     r"kindname\.(\w+), (\w+),", bad.stderr)
            expected = [(kind, key) for kind, names in HIDDEN.items() for key in names]
            require(bad.returncode == 1 and sorted(diagnostics) == sorted(expected)
                    and bad.stderr.count("compiler.err.") == len(expected),
                    "Expected a distinct missing-member error for every forbidden access\n" + bad.stderr)
            report["public"] = {name: sorted(members) for name, members in PUBLIC.items()}
            report["rejected"] = HIDDEN
    require(all(digest(jar) == report["sha256"][jar.name] for jar in jars), "Compiler inputs changed during review")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="Isolated built workspace containing mods/")
    parser.add_argument("--core-cache", action="store_true", help="Use the pair remapped for the Core consumer")
    parser.add_argument("--expect-missing", action="store_true", help="Reproduce FR01's three missing types only")
    args = parser.parse_args()
    try:
        print(json.dumps(check(args.workspace, args.core_cache, args.expect_missing), indent=2, sort_keys=True))
    except (BadZipFile, OSError, subprocess.TimeoutExpired, ValueError) as exc:
        parser.error(str(exc))
