"""Read-only checks and next steps for the Appletrain planning ledgers."""
import argparse
import csv
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[1]
PHASES = 'ABCDEFGH'
COUNTS = [5, 4, 4, 4, 4, 4, 4, 4]
EXPECTED = [f'{p}{i:02}' for p, n in zip(PHASES, COUNTS) for i in range(1, n + 1)]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def ledger(name, key):
    result = {}
    with (BASE / f'{name}.csv').open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            require(None not in row and None not in row.values(), f'{name} 列错位')
            row = {k: v.strip() for k, v in row.items()}
            k = row[key]
            require(k and k not in result, f'{name} 编号重复或为空 {k}')
            result[k] = row
    return result


def main():
    parser = argparse.ArgumentParser(description='检查任务台账、前置关系与人工证据登记')
    parser.add_argument('command', choices=['check', 'next', 'brief', 'gate'])
    parser.add_argument('target', nargs='?')
    parser.add_argument('--manifest', type=Path, help='额外检查工作区实时清单与规划范围')
    args = parser.parse_args()
    scope = json.loads((BASE / 'tools/scope.json').read_text(encoding='utf-8'))
    t = ledger('TASKS', '编号')
    x = ledger('TESTS', '用例')
    p = ledger('PHASES', '阶段')
    m = ledger('MODULES', '仓库')
    require(set(t) == set(EXPECTED) and set(p) == set(PHASES), '任务或阶段集合不完整')
    expected = scope['modules']
    modules = {k: [r[h] for h in ('层', '模组ID', '版本', '构建前置')] for k, r in m.items()}
    require(modules == expected and len({a['模组ID'] for a in m.values()}) == len(m), '规划快照模组清单不符或重复')
    if args.manifest:
        manifest = json.loads(args.manifest.read_text(encoding='utf-8-sig'))
        active = [r for r in manifest['mods'] if r['status'] == 'active' and r.get('build', True)]
        live = {r['id']: ['L'+str(r['layer']), r['mod_id'], r['version'], ' '.join(r['depends_on']) or '-'] for r in active}
        changed = sorted(i for i in set(live) | set(expected) if live.get(i) != expected.get(i))
        require(len(active) == len(live) and not changed, '实时清单与计划不一致，检查重复项或差异 | ' + ', '.join(changed))
    require(set(x) == {f'{i}-{j}' for i in t for j in (1, 2)}, '验收用例集合不完整')
    done, approved = set(), set()
    deps = {}
    for name, row in m.items():
        require(row['状态'] in {'待复核', '进行中', '受阻', '通过'}, name + ' 模组状态无效')
        if row['状态'] == '通过':
            require(row['责任人'] and row['证据'], name + ' 需要模组证据')
        for parent in row['构建前置'].split():
            require(parent == '-' or (parent in m and m[parent]['层'] <= row['层']), name + ' 模组依赖无效')
    pending = set(m)
    while pending:
        ready = {i for i in pending if not set(m[i]['构建前置'].split()) & pending}
        require(ready, '模组依赖成环')
        pending -= ready
    for i, r in x.items():
        require(r['任务'] == i[:-2] and all(r[k] for k in ('步骤', '预期', '环境')), i + ' 用例信息不完整')
        require(r['结果'] in {'未执行', '通过', '失败', '受阻'}, i + ' 结果无效')
        if r['结果'] in {'通过', '失败'}:
            require(r['证据'] and r['组合编号'], i + ' 缺少证据或组合编号')
    lo = hi = 0
    for pos, a in enumerate(PHASES):
        group = [i for i in EXPECTED if i[0] == a]
        stage = p[a]
        require((stage['起始'], stage['收口']) == (group[0], group[-1]), a + ' 阶段范围错误')
        require(stage['决定'] in {'待审', '退回', '通过'}, a + ' 决定无效')
        costs = [0, 0]
        for i in group:
            r = t[i]
            require((BASE / 'cards' / (i + '.md')).is_file(), i + ' 任务卡缺失')
            require(r['阶段'] == stage['名称'] and r['用例'].split() == [i+'-1', i+'-2'], i + ' 阶段或用例关联错误')
            low, high = map(int, r['人日'].split('-'))
            require(0 < low <= high, i + ' 估算错误')
            costs[0] += low
            costs[1] += high
            deps[i] = [] if r['前置'] == '-' else r['前置'].split()
            require((not deps[i]) == (i == 'A01') and all(d in t and d < i for d in deps[i]), i + ' 依赖缺失、逆序或成环')
            require(scope['deps'][i] == r['前置'], i + ' 与计划前置不同，请先评审变更')
            state = r['状态']
            require(state in {'待办', '进行中', '受阻', '待复核', '完成'}, i + ' 状态错误')
            if state in {'进行中', '待复核', '完成'}:
                require(set(deps[i]) <= done and set(PHASES[:pos]) <= approved, i + ' 前置或上一阶段未通过')
                require(r['负责人'], i + ' 未指派负责人')
            if state == '完成':
                require(r['复核人'] and r['交付证据'] and r['复核人'] != r['负责人'], i + ' 缺独立复核或证据')
                require(all(x[j]['结果'] == '通过' for j in r['用例'].split()), i + ' 测试未通过')
                if i == 'G04':
                    require(all(v['状态'] == '通过' for v in m.values()), 'G04 仍有模组未复核')
                if i == 'G01':
                    require(r['负责人'] != t['F01']['负责人'], '两次角色挑战应由不同作者执行')
                done.add(i)
        require(costs == [int(stage['最少人日']), int(stage['最多人日'])], a + ' 估算不一致')
        lo += costs[0]
        hi += costs[1]
        reachable = {group[-1]}
        for i in reversed(group):
            if i in reachable:
                reachable.update(deps[i])
        require(set(group) <= reachable and (not pos or p[PHASES[pos-1]]['收口'] in reachable), a + ' 收口缺少前置')
        if stage['决定'] == '通过':
            require(set(group) <= done and stage['证据'] and stage['复核人'], a + ' 阶段缺任务、复核或证据')
            approved.add(a)
    combos = {r['组合编号'] for r in x.values() if r['任务'][0] in 'FG' and r['结果'] == '通过'}
    require(len(combos) <= 1, 'F 和 G 的通过证据不是同一冻结编号')
    if args.command == 'check':
        print(f'台账结构通过 | {len(p)} 阶段 | {len(t)} 任务 | {len(x)} 用例 | {len(m)} 模组 | {lo}～{hi} 人日')
        print(f'已完成 {len(done)} 项，已批准 {len(approved)} 阶段。证据真实性需人工复核。')
    elif args.command == 'brief':
        require(args.target in t, '请提供任务号，例如 A01')
        print((BASE / 'cards' / (args.target + '.md')).read_text(encoding='utf-8'))
        print('台账当前状态', t[args.target]['状态'], '。执行前再核对 next 和实时工作树。')
    elif args.command == 'next':
        for a in PHASES:
            if a in approved:
                continue
            print(a, p[a]['名称'], '阶段决定', p[a]['决定'])
            for i in EXPECTED:
                if i[0] != a or i in done:
                    continue
                if t[i]['状态'] != '待办' or set(deps[i]) <= done:
                    print('可开工' if t[i]['状态'] == '待办' else t[i]['状态'], i, t[i]['任务'], t[i]['主责岗位'])
            if all(i in done for i in t if i[0] == a):
                print('请独立复核公共检查并填写 PHASES.csv')
            break
        else:
            print('阶段已登记完成，正式发布另行决定')
    else:
        require(args.target in list(PHASES) + [None], '阶段参数为 A 至 H')
        target = args.target or 'H'
        missing = [a for a in PHASES if a <= target and a not in approved]
        if missing:
            print('尚未通过', ' '.join(missing), '。请检查 next 与 PHASES.csv。')
            return 2
        print('截至', target, '的台账证据登记完整，发布仍需独立审批。')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        sys.exit(f'检查失败 | {exc}')
