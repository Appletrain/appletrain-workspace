"""Use a fresh copy of the designated Linux test host's client and existing libraries."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import uuid

root = Path(__file__).resolve().parent.parent
qa = root.parent
preset = os.environ.get("PRESET", "CLASSIC")
if preset not in ("CLASSIC", "PRODUCTION_V5"):
    raise ValueError("Unknown preset")
fixture = root / "fixtures" / preset / "client"
server_files = root / "fixtures/server"
flags = ("-Djdk.net.hosts.file=loopback.hosts", "-XX:ActiveProcessorCount=2", "-Xms160m")


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def name(value):
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", value), f"Invalid test name {value!r}")
    return value


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage_jar(source, destination):
    """Share read-only test copies by digest. Never link a live client or an input JAR."""
    cache = root / "jar-copies"
    cache.mkdir(exist_ok=True)
    fingerprint = digest(source)
    entry = cache / fingerprint
    if not entry.exists():
        with source.open("rb") as stream, entry.open("xb") as output:
            shutil.copyfileobj(stream, output)
        entry.chmod(0o444)
    require(not entry.is_symlink() and digest(entry) == fingerprint, "Damaged QA copy")
    os.link(entry, destination)


def player_id(username):
    return str(uuid.UUID(bytes=hashlib.md5(("OfflinePlayer:" + username).encode()).digest(), version=3))


@contextmanager
def display(size="1280x720"):
    with subprocess.Popen(["Xvfb", "-displayfd", "1", "-screen", "0", size + "x24", "-nolisten", "tcp"],
                          stdout=subprocess.PIPE, text=True) as xvfb:
        try:
            display_id = xvfb.stdout.readline().strip()
            require(display_id.isdecimal(), "No Xvfb display")
            yield dict(os.environ, DISPLAY=":" + display_id, LIBGL_ALWAYS_SOFTWARE="1",
                       ALSOFT_DRIVERS="null", LP_NUM_THREADS="2")
        finally:
            stop(xvfb)


def libraries(server):
    cp = (server_files if server else fixture) / "classpath.txt"
    folder = server_files / "libs" if server else qa / "libraries"
    entries = [folder / Path(item).name for item in cp.read_text().strip().split(os.pathsep)]
    require(entries and all(f.is_file() for f in entries), "Incomplete test host library set")
    return entries


def setup(run, upstream, probes, server=False, *, use_window_args=False):
    require(os.geteuid() != 0, "Run under the designated test account")
    require((root / "fixtures").is_dir(), "Requires the isolated test host fixtures")
    folder = (root / upstream).resolve()
    require(folder.is_relative_to(root) and folder.is_dir(), "Unrecognized upstream directory")
    inputs = sorted(folder.glob("*.jar"))
    require(inputs, "Empty upstream")
    run.mkdir(parents=True)
    mods = run / "mods"
    mods.mkdir()
    files = sorted((fixture / "mods").glob("*.jar"))
    require(files, "Empty fixture")
    if server:
        files = [p for p in files if not p.name.startswith("modmenu-")]
        shutil.copy2(fixture.parent / "server/eula.txt", run / "eula.txt")
    else:
        options = run / "options.txt"
        shutil.copy2(fixture / "options.txt", options)
        if use_window_args:
            # The installed client can override --width and --height. Reset only this copy.
            text = re.sub(r"(?m)^(overrideWidth|overrideHeight):\d+$", r"\1:0", options.read_text())
            options.write_text(text)
    for src in [*files, *inputs, *(root / "inbox" / name(p) for p in probes)]:
        dest = mods / src.name
        require(src.suffix == ".jar" and not dest.exists(), src.name)
        stage_jar(src, dest)
    (run / "loopback.hosts").write_text("127.0.0.1 localhost\n::1 localhost\n", encoding="ascii")
    config = run / "config"
    config.mkdir()
    (config / "starrailexpress.json").write_text(json.dumps({"balanceProfile": preset}))
    (config / "npcai-server.json").write_text(json.dumps({"_template_version": 0, "web_bridge": {"enabled": False}}))
    (config / "voicechat").mkdir()
    (config / "voicechat/voicechat-server.properties").write_text("bind_address=127.0.0.1\nport=0\n")
    if not server:
        (config / "modmenu.json").write_text(json.dumps({"update_checker": False}))
    info = {
        "mods": {f.name: digest(f) for f in sorted(mods.iterdir())},
        "preset": preset, "config": {p.relative_to(config).as_posix(): digest(p)
                                     for p in sorted(config.rglob("*")) if p.is_file()},
        "libraries": {p.name: digest(p) for p in libraries(server)},
        "fixture": digest((server_files if server else fixture) / "classpath.txt"),
        "java": subprocess.run(["java", "-version"], capture_output=True, text=True, check=True).stderr.splitlines()[0],
    }
    (run / "inputs.json").write_text(json.dumps(info, indent=2) + "\n")


def stop(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=10)


def launch(run, username, env, extra=(), width=960, height=540):
    cp = os.pathsep.join(map(str, libraries(False)))
    args = ["java", "-cp", cp, *flags, "-Xmx2592m", "-Dmax.bg.threads=2",
            "-Djava.library.path=" + str(fixture / "natives"), *extra,
            "net.fabricmc.loader.impl.launch.knot.KnotClient", "--username", username, "--uuid", player_id(username),
            "--accessToken", "0", "--version", "1.21.1", "--gameDir", str(run), "--assetIndex", "1.21.1-17",
            "--assetsDir", str(qa / ".gradle/caches/fabric-loom/assets"), "--width", str(width), "--height", str(height)]
    with (run / "out.log").open("w") as log:
        return subprocess.Popen(args, cwd=run, env=env, stdout=log, stderr=subprocess.STDOUT)


def round_trip(run, args):
    """Two distinct installed clients with separate offline identities, options and game directories."""
    from closeout_checks import client_result

    peer = run.with_name(run.name + "-host")
    setup(peer, args.upstream, args.probes, use_window_args=True)
    require((run / "inputs.json").read_bytes() == (peer / "inputs.json").read_bytes(), "Mismatched peer")
    key = uuid.uuid4().hex
    opts = ["-Dcloseout.run=" + key, "-Dcloseout.profile=" + preset]
    marker = run.parent / (key + ".stop")
    with display("2048x1200") as env, display() as peer_env:
        host = launch(peer, "TestHost", peer_env, [*opts, "-Dcloseout.host=true"], 800, 500)
        try:
            client = launch(run, "SreSolo", env, [*opts, "-Dcloseout.externalHost=true"], 1920, 1080)
            try:
                deadline = time.monotonic() + 890
                while client.poll() is None:
                    require(time.monotonic() < deadline, "Round timed out")
                    require(host.poll() is None or marker.exists() and host.returncode == 0, "Loopback peer exited")
                    time.sleep(.5)
                require(client.returncode == 0 and (run / "round.txt").read_text().strip() == "PASS",
                        "Client round failed")
                require(marker.exists() and host.wait(timeout=70) == 0, "Peer did not close cleanly")
                result = client_result((run / "out.log").read_text(errors="replace"), preset)
                print(args.label, "PASS", result["transitions"], "transitions,", len(result["replays"]), "replays")
            finally:
                stop(client)
        finally:
            if not marker.exists():
                marker.write_text("stop")
            stop(host)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", type=name)
    parser.add_argument("upstream")
    parser.add_argument("suite", choices=["vote", "world", "round"])
    parser.add_argument("probes", nargs="+")
    args = parser.parse_args()
    report = {"vote": "vote-cycle.txt", "world": "world-cycle.txt", "round": "round.txt"}[args.suite]
    run = root / "solo" / args.label
    setup(run, args.upstream, args.probes, use_window_args=args.suite == "round")
    if args.suite == "round":
        round_trip(run, args)
        return
    with display() as env:
        proc = launch(run, "SreSolo", env)
        try:
            code = proc.wait(timeout=580)
            result = (run / report).read_text().strip() if (run / report).exists() else "MISSING"
            print(args.label, code, result, flush=True)
            require(code == 0 and result.startswith("PASS"), "Client test failed")
        finally:
            stop(proc)


if __name__ == "__main__":
    main()
