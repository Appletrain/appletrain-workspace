"""Show technical results separately from tasks and formal phase decisions, without writing to the package."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import plan


REGISTERED = "a2b772421a421e36ff71efe1ee902999f43fa31f70557207b5e27dc382fba7df"


def registered_inputs():
    raw = (plan.BASE / "evidence/budget-fr07-inputs.json").read_bytes()
    plan.require(sha256(raw).hexdigest() == REGISTERED, "H03 预登记摘要变化")
    return json.loads(raw)


def check_plan(measured, inputs, version):
    drivers = {Path(file).name: sha for file, sha in inputs["drivers"].items()}
    plan.require(measured["jobs"] == inputs["plans"][version], "H03 运行次序与预登记不符")
    plan.require(measured["isolationBudget"] == inputs["budget"]
                 and measured["script"] == inputs["benchmark"]
                 and [measured["releasePins"][key]["sha256"] for key in ("old", "new")] == inputs["pins"]
                 and measured["driver"] == {key: drivers[key] for key in (
                     "all.init.gradle", "perf.init.gradle", "views.py", "run.py")}
                 and (measured["warmup"], measured["ticks"]) == (600, 6000),
                 "H03 预算、输入或采样条件与预登记不符")


def performance(root, inputs):
    """Count only contiguous, finished summaries. Leave final raw-data validation to view_budget.py."""
    total = sum(map(len, inputs["plans"].values()))
    done = samples = checks = leaks = 0
    for version, jobs in inputs["plans"].items():
        batch = root / ("h03-" + version)
        if not (batch / "plan.json").is_file():
            break
        measured = json.loads((batch / "plan.json").read_bytes())
        check_plan(measured, inputs, version)
        for size, pair, tag, fault in jobs:
            file = batch / f"{size}-{pair}-{tag}-{fault}" / "summary.json"
            if not file.is_file():
                break
            try:
                row = json.loads(file.read_bytes())
            except json.JSONDecodeError:
                break
            plan.require([row["players"], row["pair"], row["version"]] == [size, pair, tag]
                         and row["samples"] == measured["ticks"]
                         and all(type(row[k]) is int for k in ("players", "pair", "samples", "checks", "leaks"))
                         and 0 <= row["leaks"] <= row["checks"], "H03 窗口身份、长度或检查计数不符")
            done += 1
            samples += row["samples"]
            checks += row["checks"]
            leaks += row["leaks"]
        else:
            continue
        break
    return f"H03 已产出 {done}/{total} 个窗口，{samples:,} tick，{checks:,} 次权限检查，越权 {leaks} 次。结果以预算复核为准。"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, help="同时核对活动清单")
    parser.add_argument("--performance", type=Path, help="可选的本地 H03 测量根目录")
    args = parser.parse_args()
    check = [sys.executable, "-B", str(plan.BASE / "tools/plan.py"), "check"]
    if args.manifest:
        check.extend(["--manifest", str(args.manifest)])
    subprocess.run(check, check=True, stdout=subprocess.DEVNULL)
    tasks = plan.ledger("TASKS", "编号")
    cases = plan.ledger("TESTS", "用例")
    stages = plan.ledger("PHASES", "阶段")
    modules = plan.ledger("MODULES", "仓库")
    passed = [i for i, value in cases.items() if value["结果"] == "通过"]
    closed = [i for i, value in tasks.items() if value["状态"] == "完成"]
    approved = sum(row["决定"] == "通过" for row in stages.values())
    print(f"技术用例通过 {len(passed)}/{len(cases)}，任务完成 {len(closed)}/{len(tasks)}，阶段批准 {approved}/{len(stages)}")
    for key in plan.PHASES:
        done = sum(i.startswith(key) for i in passed)
        count = sum(i.startswith(key) for i in cases)
        completed = sum(i.startswith(key) for i in closed)
        cards = sum(i.startswith(key) for i in tasks)
        print(f"{key}  {stages[key]['名称']}  用例 {done}/{count}  任务 {completed}/{cards}  {stages[key]['决定']}")
    if args.performance:
        print(performance(args.performance, registered_inputs()))
    for i, row in cases.items():
        if i not in passed:
            print(i, row["结果"], row["备注"], row["证据"])
    for i in plan.EXPECTED:
        if i not in closed:
            print("首项未完成任务", i, tasks[i]["状态"], tasks[i]["备注"])
            break
    counts = Counter(row["状态"] for row in modules.values())
    print("模组", "，".join(f"{key} {value}" for key, value in counts.items()))
    for name, row in modules.items():
        if row["状态"] == "受阻":
            print("受阻模组", name, row["证据"])


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, csv.Error, subprocess.CalledProcessError) as error:
        sys.exit(f"无法汇总进度 | {error}")
