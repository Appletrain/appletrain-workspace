"""Identical client acceptance checks on the workstation and isolated test host."""
from collections import Counter
import re


def client_result(log, preset="PRODUCTION_V5"):
    profiles = re.findall(r"\[acceptance\] client profile=(\S+) override=(\S+)", log)
    if preset not in ("CLASSIC", "PRODUCTION_V5") or profiles != [(preset, str(preset == "PRODUCTION_V5").lower())] * 6:
        raise ValueError("Missing or inconsistent client preset or override")
    if "[acceptance] Suika client HUD bindings and labels passed" not in log:
        raise ValueError("Missing client Suika HUD check")
    replays = re.findall(r"\[acceptance\] replay READY (\S+)", log)
    ledger = Counter(re.findall(r"\[acceptance\] (\w+) delta=", log))
    joins = log.count("[acceptance] joined local multiplayer ")
    switches = log.count("[acceptance] switching to singleplayer ")
    catalogs = re.findall(r"\[acceptance\] role catalog matched (\d+) roles ([0-9a-f]{64})", log)
    if len(catalogs) != 5 or len(set(catalogs)) != 1:
        raise ValueError("Missing or inconsistent multiplayer role catalog")
    if (len(replays) != 6 or len(set(replays)) != 6 or len(ledger) != 13
            or set(ledger.values()) != {6} or joins != 5 or switches != 5):
        raise ValueError("Incomplete replay, ledger or session coverage")
    return {"profile": preset, "replays": replays, "ledger": ledger, "transitions": joins + switches,
            "roles": int(catalogs[0][0]), "role_catalog_sha256": catalogs[0][1]}
