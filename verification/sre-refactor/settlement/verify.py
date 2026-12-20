"""Read a completed C04 GameTest world. Never update the world or trigger a claim."""

import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from uuid import UUID


TASK = "habitrain_lottery:play_matches"
TRACE = "death, bounty, allow, before, finalize, end, core, stats, settled, settled, store, complete"


def require(value, reason):
    if not value:
        raise ValueError(reason)


def verify(run):
    digests = {}

    def read(relative):
        data = (run / relative).read_bytes()
        digests[relative] = hashlib.sha256(data).hexdigest()
        return data.decode("utf-8")

    def lottery(relative):
        return json.loads(read("world/habitrain_lottery/" + relative))

    tests = ET.fromstring(read("reports/settlement.xml")).findall(".//testcase")
    require(len(tests) == 1 and tests[0].get("name") == "settlementgametest.killandtimeoutonsametick"
            and not list(tests[0]), "Expected one passing settlement test, no failures or skips")
    log = read("logs/latest.log")
    events = re.findall(r"\[c04\] tick=(\d+) request=(\S+) core=(\S+) match=(\S+) victim=(\S+) killer=(\S+) "
                        r"bounty=(\d+) progress=3,1 claimed=1 apples=60 events=\[(.*?)]", log)
    require(len(events) == 1, "Missing or repeated successful settlement trace")
    tick, request, core, match, victim, killer, bounty, trace = events[0]
    require(all(str(UUID(key)) == key for key in (request, match, victim, killer))
            and victim != killer, "Invalid or overlapping player and match identities")
    require(re.fullmatch(rf"minecraft:overworld\|{tick}\|[1-9]\d*", core), "Core fingerprint uses another tick")
    require(trace == TRACE and int(bounty) > 0, "Unexpected event order or missing kill bounty")
    transitions = re.findall(r"\[GameEndTransition\] broadcast dim=(\S+) winStatus=(\S+) ready=(\S+) sent=(\d+)", log)
    require(transitions == [("minecraft:overworld", "TIME", stage, "2") for stage in ("false", "true")]
            and log.count("Game Stopped!") == 1, "Missing, wrong or duplicate Core transition phase")
    require(log.count(f"全局战绩 {match} 已保存") == 1 and log.count("(MatchRecordService) 全局战绩") == 1,
            "Expected exactly one acknowledged Lottery save")

    index = read("world/habitrain_lottery/records/index.jsonl").splitlines()
    require(len(index) == 1, "Expected one index row")
    files = run / "world/habitrain_lottery/records/matches"
    require([p.name for p in files.glob("*.json")] == [match + ".json"], "Missing or extra match entity")
    summary = json.loads(index[0])
    record = lottery("records/matches/" + match + ".json")
    require(summary["matchId"] == record["matchId"] == match
            and summary["createdAt"] == record["createdAt"]
            and summary["winningTeam"] == record["winningTeam"] == "TIME"
            and summary["playerCount"] == record["playerCount"] == 2, "Index and match disagree")
    roster = {row["uuid"]: (row["name"], row["alive"], row["won"]) for row in record["players"]}
    require(len(record["players"]) == 2 and roster == {
        victim: ("c04_passenger", False, True), killer: ("c04_killer", True, False)
    }, "Unexpected settlement roster")
    kills = [e for e in record["events"] if e["type"] == "PLAYER_KILL"]
    require(len(kills) == 1 and kills[0]["actorName"] == "c04_killer", "Expected one kill by the killer")
    payments = [json.loads(e["textJson"]) for e in record["events"] if e["type"] == "CUSTOM_EVENT"]
    payments = [p["with"] for p in payments if p.get("translate") == "habitrain_lottery.records.event.kill_coin"]
    require(len(payments) == 1 and [item["text"] for item in payments[0]] == ["c04_killer", bounty],
            "Missing, wrong or duplicate bounty payment")
    totals = [json.loads(e["textJson"]) for e in record["events"]
              if e["type"] == "ECON_SUMMARY" and e["actorName"] == "c04_killer"]
    require(len(totals) == 1 and totals[0]["with"][6]["text"] == bounty,
            "Lottery economy summary differs from the single in-game bounty")
    replay = json.loads(read("game_replay.json"))
    kills = [(e.get("sourcePlayer"), e.get("targetPlayer"), e.get("itemUsed"))
             for e in replay["timeline"] if e["type"] == "PLAYER_KILL"]
    require(kills == [(killer, victim, "starrailexpress:knife_stab")] and replay["winningTeam"] == "TIME"
            and replay["playerResults"] == {victim: True, killer: False}, "Unexpected replay identities or winners")

    config = Path(__file__).with_name("daily_tasks.json").read_text(encoding="utf-8")
    require(lottery("config/daily_tasks.json") == json.loads(config), "Test board differs from the isolated configuration")
    paid = lottery("players/" + victim + ".json")
    other = lottery("players/" + killer + ".json")
    day = paid["dailyTaskEpochDay"]
    grant = f"habitrain_lottery:daily_task:play_matches:{day}"
    require(type(day) is int and day > 0 and day == other["dailyTaskEpochDay"], "Mixed daily task days")
    for actor, progress, amount, keys, claims in [(paid, 3, 60, [grant], [TASK]), (other, 1, 0, [], [])]:
        require(actor["dailyTaskProgress"].get(TASK) == progress and actor["greenApples"] == amount,
                "Task progress or apple balance differs")
        require(actor["dailyTaskClaims"] == claims and actor["rewardReceipts"] == keys
                and actor["recentGrants"] == keys, "Missing or duplicate claim, receipt or business key")
        require(actor["pendingRewardReceipts"] == [] and actor["dailyTaskPending"] == [],
                "Unresolved claim or receipt")
    pending = run / "world/habitrain_lottery/reward-deliveries"
    require(not any(pending.rglob("*.json")), "Unresolved reward delivery")
    return dict(tick=int(tick), request=request, core=core, match=match, victim=victim, killer=killer,
                bounty=int(bounty), grant=grant, progress=[3, 1], apples=[60, 0], trace=trace, sha256=digests)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path, help="Isolated GameTest run directory containing reports and world")
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.run), indent=2, sort_keys=True))
    except (OSError, ValueError, AttributeError, KeyError, TypeError, IndexError, ET.ParseError) as exc:
        parser.error(str(exc))
