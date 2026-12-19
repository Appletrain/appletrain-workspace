"""Build a progress workbook, role reports and restartable matrices using Python 3."""
from collections import Counter, defaultdict
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = HERE.parent / 'role-description-tests.xlsx'
MATRIX = HERE / 'matrix'
ROLES = HERE / 'roles'
VIEWS = dict(function='功能', first='第一人称', rear='F5背面', front='F5正面', observer='真实玩家',
             target='目标', ally='队友', enemy='敌方', spectator='旁观', sync='多端同步', review='视觉复核')
STATES = ('NOT_TESTED', 'BLOCKED', 'NEEDS_REVIEW', 'PASS', 'FAIL', 'N/A')


def read_book():
    with ZipFile(BASE) as z:
        strings = [''.join(x.itertext()) for x in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        sheets = {}
        for i, sheet in enumerate(ET.fromstring(z.read('xl/workbook.xml')).findall('.//{*}sheet'), 1):
            tree = ET.fromstring(z.read(f'xl/worksheets/sheet{i}.xml'))
            sheets[sheet.get('name')] = [[strings[int(c.findtext('{*}v'))] if c.get('t') == 's'
                                          else c.findtext('{*}v', '') for c in row]
                                         for row in tree.findall('.//{*}row')]
    md = BASE.with_suffix('.md').read_text(encoding='utf-8')
    for name, col in [('角色场景', 5), ('修饰符', 4), ('联动专项', 3), ('外观联动', 2)]:
        for r in sheets[name][1:]:
            if r[0] not in md or r[col] not in md:
                raise ValueError(f'Markdown mismatch {r[0]}')
    batches = Counter(r[2] for r in sheets['角色场景'][1:])
    if max(batches.values()) > 10 or list(batches) != re.findall(r'^### ([a-z-]+-\d\d)$', md, re.M):
        raise ValueError('Check batch assignments')
    return sheets


def write_book(tabs):
    # Preserve the checklist's styling. Generate clean relationships and inline strings.
    doc = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    main = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    package = 'http://schemas.openxmlformats.org/package/2006'
    mime = 'application/vnd.openxmlformats-officedocument.'
    rels = [f'<Relationships xmlns="{package}/relationships">']
    sheets = [f'<workbook xmlns="{main}" xmlns:r="{doc}"><sheets>']
    types = [f'<Types xmlns="{package}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>']
    def add(path, kind, content, tag):
        types.append(f'<Override PartName="/xl/{path}" ContentType="{mime}{content}+xml"/>')
        rels.append(f'<Relationship Id="{tag}" Type="{doc}/{kind}" Target="{path}"/>')
    temp = HERE / 'audit.tmp'
    with ZipFile(temp, 'w', ZIP_DEFLATED) as out, ZipFile(BASE) as z:
        out.writestr('_rels/.rels', f'<Relationships xmlns="{package}/relationships"><Relationship Id="rId1" Type="{doc}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        types.append(f'<Override PartName="/xl/workbook.xml" ContentType="{mime}spreadsheetml.sheet.main+xml"/>')
        for path, kind, content in [('theme/theme1.xml', 'theme', 'theme'), ('styles.xml', 'styles', 'spreadsheetml.styles')]:
            add(path, kind, content, kind)
            out.writestr('xl/' + path, z.read('xl/' + path))
        for n, (name, (widths, rows)) in enumerate(tabs.items(), 1):
            path = f'worksheets/sheet{n}.xml'
            add(path, 'worksheet', 'spreadsheetml.worksheet', f'rId{n}')
            sheets.append(f'<sheet name="{name}" sheetId="{n}" r:id="rId{n}"/>')
            cols = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'[:len(widths)]
            assert len(widths) == len(cols)
            area = f'A1:{cols[-1]}{len(rows)}'
            xml = [f'<worksheet xmlns="{main}"><dimension ref="{area}"/><sheetViews><sheetView workbookViewId="0"><pane xSplit="1" ySplit="1" topLeftCell="B2" activePane="bottomRight" state="frozen"/></sheetView></sheetViews><cols>']
            xml.extend(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(widths, 1))
            xml.append('</cols><sheetData>')
            colors = set()
            for i, row in enumerate(rows, 1):
                assert len(row) == len(cols), (name, i, row)
                cells, height = [], 2
                for j, (c, val, width) in enumerate(zip(cols, row, widths)):
                    value = str(val)
                    assert len(value) < 32767, (name, i, c)
                    height = max(height, sum(1 + len(line.encode('gb18030')) // (width - 1) for line in value.splitlines()))
                    style = 1 if i == 1 else (2 if j == 0 else 3) + 2 * (i % 2)
                    if i > 1 and value in STATES:
                        colors.add(c)
                    if type(val) in (int, float):
                        cells.append(f'<c r="{c}{i}" s="{style}"><v>{val}</v></c>')
                    else:
                        cells.append(f'<c r="{c}{i}" s="{style}" t="inlineStr"><is><t xml:space="preserve">{escape(value)}</t></is></c>')
                xml.append(f'<row r="{i}" ht="{min(405, height * 16)}" customHeight="1">'+''.join(cells)+'</row>')
            xml.append(f'</sheetData><autoFilter ref="{area}"/>')
            if colors:
                refs = ' '.join(f'{c}2:{c}{len(rows)}' for c in sorted(colors))
                xml.append(f'<conditionalFormatting sqref="{refs}">')
                for p, status in enumerate(('FAIL', 'PASS', 'BLOCKED', 'NEEDS_REVIEW')):
                    xml.append(f'<cfRule type="cellIs" dxfId="{p}" priority="{p+1}" operator="equal"><formula>"{status}"</formula></cfRule>')
                xml.append('</conditionalFormatting>')
            out.writestr('xl/'+path, ''.join(xml)+'</worksheet>')
        out.writestr('xl/workbook.xml', ''.join(sheets)+'</sheets></workbook>')
        out.writestr('xl/_rels/workbook.xml.rels', ''.join(rels)+'</Relationships>')
        out.writestr('[Content_Types].xml', ''.join(types)+'</Types>')
    with ZipFile(temp) as z:
        for filename in z.namelist():
            ET.fromstring(z.read(filename))
    temp.replace(HERE / 'audit.xlsx')


@cache
def resource(path):
    data = (ROOT / path).read_bytes()
    text = data.decode('utf-8-sig')
    return json.loads(text), text.splitlines(), sha256(data).hexdigest()


def original(where, key, digest=None):
    path, n = where.rsplit('#L', 1)
    lang, lines, actual = resource(path)
    if (digest and actual != digest) or key not in lines[int(n)-1]:
        raise ValueError(f'Changed resource {where} {key}')
    return lang[key]


def optional(path, default):
    file = HERE / path
    return json.loads(file.read_text(encoding='utf-8')) if file.exists() else default


def save(path, text):
    temp = path.with_suffix('.tmp')
    temp.write_text(text, encoding='utf-8')
    temp.replace(path)



def checks(section, raw):
    """Generate review candidates, preserving full context and all uncertainty."""
    groups = [s.strip(' •-') for s in re.split(r'[；。\n]+', raw) if s.strip(' •-')]
    for s in groups or [raw]:
        yield s, '复现文案条件，核对结果与生效对象'
    if section in ('公告与简述', '组合', '外观', '角色对照', '修饰符简述'):
        return
    if '基础面板' in raw:
        for part in raw.partition('：')[2].split('、'):
            yield part, '自然开局，逐项检查初始状态或尝试对应动作'
    if '冷却' in raw or re.search(r'\bCD\b', raw, re.I):
        if '无冷却' in raw:
            yield raw, '连续触发两次，排除重复键过滤'
        else:
            for when in ('到期前一刻', '刚到期', '到期后一刻'):
                yield raw, f'从实际起算事件计时，{when}重试并记录剩余 tick'
    for distance in dict.fromkeys(re.findall(r'(\d+(?:\.\d+)?)\s*格(?!子)', raw)):
        for delta in (-0.01, 0, 0.01):
            if float(distance) + delta >= 0:
                yield raw, f'固定高度与朝向，在 {float(distance)+delta:g} 格触发并记判定坐标'
        yield raw, f'保持距离在 {distance} 格内，加实心遮挡后重试'
        yield raw, f'保持直线距离在 {distance} 格内，改变高度后重试'
    if '商店' in section+raw or re.search('消耗|支付|花费|花掉|扣除', raw):
        for cost in dict.fromkeys(re.findall(r'(?<![+\d])(\d+)\s*金币', raw)):
            for balance in (int(cost)-1, int(cost), int(cost)+1):
                if balance >= 0:
                    yield raw, f'核清价格或消耗后，以 {balance} 金币触发，记录余额变化和到账情况'
        if '限购' in section+raw:
            yield raw, '当局达到上限后再购买，检查扣款和到账'
            yield raw, '下一局再次购买，检查次数是否恢复'
    if '身份与生成' in section or '自然生成' in raw:
        yield raw, '记录模式、人数、自然开局样本量与实际分配次数，不用强制赋职推断概率'
    if '胜负' in section or '胜利' in raw:
        yield raw, '只差一个胜利条件时检查提前结算，再补齐并对照结算名单和回放'
    if any(key in raw for key in ('目标', '指定', '绑定', '附身')):
        yield raw, '同一条件改选无效目标，检查拒绝提示、扣费与冷却'
        yield raw, '选中后目标断线，核对旧目标清除与重连画面'
    if any(key in raw for key in ('持续', '变身', '引导', '隐身', '附身', '变形', '蓄力')):
        for event in ('手动取消', '施法者死亡', '切换身份', '回合结束后重新开局', '观察端离开再返回渲染范围'):
            yield raw, f'生效期间{event}，比较两端状态、模型、名牌和残留'


def audit_log():
    path = HERE / 'reviews.jsonl'
    latest = defaultdict(dict)
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            status, view = item['status'], item['view']
            if view not in VIEWS or status not in STATES or not item['detail'].strip():
                raise ValueError('Invalid review '+item['check'])
            if status in ('PASS', 'FAIL'):
                proof = (HERE / item['evidence']).resolve()
                if not proof.is_relative_to(HERE) or not proof.is_file() or not item.get('real_input'):
                    raise ValueError('Missing real evidence '+item['check'])
                if view != 'function' and not item.get('visual_review'):
                    raise ValueError('Visual review required '+item['check'])
            latest[item['check']][view] = item
    return latest


def main():
    data = read_book()
    MATRIX.mkdir(exist_ok=True)
    ROLES.mkdir(exist_ok=True)
    inventory = {m['id']: m for m in optional('inventory.json', [])}
    health = optional('health.json', {})
    registered = set(health.get('roles', []))
    mods = json.loads((ROOT / 'workspace.manifest.json').read_text(encoding='utf-8'))['mods']
    code = optional('sre/index.json', {}) | optional('addons/index.json', {})
    live = optional('live.json', [])
    reviews = audit_log()
    entries = {r[0]: r for r in data['角色场景'][1:]}
    source = {r[0]: r for r in data['角色来源'][1:]}
    texts, extra, tasks, by_batch = {}, defaultdict(list), defaultdict(list), defaultdict(list)
    tabs = {}
    def table(name, header, widths):
        rows = [header.split()]
        tabs[name] = (widths, rows)
        return rows
    summary = table('总体进度', '项目 数量 口径或来源', [32, 19, 95])
    modules = table('模组清单', '仓库 FabricID manifest版本 构建 运行包版本 是否加载 SHA-256', [26, 25, 20, 10, 20, 16, 70])
    roster = table('角色清单', '编号 名称 批次 目录ID 候选注册ID 类型 文案阵营 分支候选 剧本记录数 实机专项操作 检查重点 详细报告', [12,20,26,38,38,14,28,14,14,58,57,23])
    features = table('技能功能测试', '子编号 名称 批次 章节 操作与对照 原文或核对规则 功能 实际记录与证据', [21,20,26,28,54,66,19,60])
    visuals = table('第三人称表现', '子编号 名称 观察重点 第一人称 F5背面 F5正面 真实玩家 目标 视觉复核 实现索引 证据与结论', [21,20,56,19,19,19,19,19,19,24,60])
    sync = table('多客户端同步', '子编号 名称 真实玩家 目标 队友 敌方 旁观 同步 证据与结论', [21,20,19,19,19,19,19,19,60])
    renders = table('渲染实现方式', '编号 名称 角色级源码线索 归属与限制', [12,20,114,48])
    table('缺陷汇总', '编号 严重度 模组 角色 触发与复现 预期 实际 证据 代码位置 原因 修复建议 复测', [14,12,22,17,40,34,34,50,52,30,30,22])
    table('表现优化建议', '编号 角色 技能 建议 依据 优先级', [18,20,26,60,60,18])
    gaps = table('阻塞与未覆盖项目', '编号 名称 未测功能数 阻塞功能数 待核功能数 后续工作', [14,20,14,14,14,76])
    runs = table('复测记录', '编号 剧本 剧本状态 证据 结果与限制', [12,36,20,60,85])
    progress = table('批次进度', '批次 条目 对照与分支候选 功能通过 失败 阻塞 待核 未测 不适用 矩阵', [28,12,20,14,14,14,14,14,14,48])
    registry = table('注册核对', '候选或运行时ID 清单编号 实机登记 对照结果', [48,32,16,62])
    mapping = defaultdict(list)
    for rid, src in source.items():
        mapping[src[3]].append(rid)
    for role_id in sorted(set(mapping) | registered):
        matches = mapping[role_id]
        hit = role_id in registered
        message = '待核' if not health else ('候选未命中，需核别名、模式或条件' if not hit else ('运行时独有，需补对照' if not matches else ('多条文案，需核替换' if len(matches)>1 else '候选 ID 命中')))
        registry.append([role_id, '、'.join(matches), '待核' if not health else ('是' if hit else '否'), message])
    comparison = table('文案对照', '编号 翻译键 原文 来源', [16,45,86,72])
    for m in mods:
        info = inventory.get(m['id'], {})
        loaded = m['mod_id'] in health['mods'] if 'mods' in health else info.get('loaded')
        modules.append([m['id'], m['mod_id'], m['version'], str(m.get('build', True)), info.get('version', ''),
                        {True:'是', False:'否'}.get(loaded, '待核'), info.get('sha256', '')])
    tabs['缺陷汇总'][1].append(['AT-1216-001','P2','paths-role','吉良吉影','头像右击引爆后 s052','冷却最多 100 tick','剩余 191 tick','issues.md 与 pathsrole_kira_full/responses.jsonl','PacketHandler.handleKiraDetonate 266、handleKiraDetonateAll 376','写入 200 tick','统一冷却常量并测边界','单体已复现'])
    tabs['表现优化建议'][1].append(['VIS-01','伊吹萃香','缩放','补测小体型名牌遮挡及饰品层','small.jpg','P3'])
    for row in live:
        runs.append([row[k] for k in ('id', 'case', 'status', 'evidence', 'detail')])
    for rid, row in entries.items():
        src = source[rid]
        texts[rid] = original(src[7], src[8], src[9])
        tasks[rid].append((rid+'-S', '角色对照', row[6], row[5]))
    for num, _, _, section, text, *_ in data['文案分项'][1:]:
        tasks[num[:4]].append((num, section, text, ''))
    for rid, _, _, key, _, where, *_ in data['文案对照'][1:]:
        text = original(where, key)
        extra[rid].append((key, where, text))
        num = f'{rid}-A{len(extra[rid]):02d}'
        comparison.append([num, key, text, where])
        tasks[rid].append((num, '公告与简述', text, '与图鉴及对应事件的实际提示逐句核对'))
    for r in data['修饰符'][1:]:
        k = r[0]
        tasks[k].append((k, '修饰符', r[5], r[4]))
        if r[6]:
            tasks[k].append((k+'-A', '修饰符简述', r[6], '与修饰符详情及实际触发核对'))
        for path in r[-1].splitlines():
            for key, text in resource(path)[0].items():
                if key.startswith('announcement.') and key.endswith('.'+r[3]) and 'modifier' in key:
                    comparison.append([k, key, text, path])
                    tasks[k].append((k+'-B'+str(len(tasks[k])), '公告与简述', text, '核对修饰符公告'))
        entries[k] = [k, r[1], 'modifiers', r[2]+':'+r[3], '修饰符', r[4], r[4]]
    for r in data['联动专项'][1:]:
        tasks[r[0]].append((r[0], '组合', r[4], r[3]))
        entries[r[0]] = [r[0], r[1], 'cross', r[2], '组合', r[3], r[5]]
    for r in data['外观联动'][1:]:
        tasks[r[0]].append((r[0], '外观', r[3], r[2]))
        entries[r[0]] = [r[0], r[1], 'cosmetics', r[1], '外观', r[2], r[3]]
    processed = set()
    for rid, row in entries.items():
        _, name, batch, role, kind, plan, focus = row[:7]
        cases = [run for run in live if run['id'] == rid]
        stats = Counter()
        lines = []
        for num, section, text, instruction in tasks[rid]:
            for j, (claim, operation) in enumerate(checks(section, text), 1):
                check = f'{num}.{j:02d}'
                if check in processed:
                    raise ValueError('Duplicate '+check)
                processed.add(check)
                if instruction:
                    operation = instruction+'。'+operation
                observed = reviews.get(check, {})
                status = {v: observed.get(v, {}).get('status', 'NOT_TESTED') for v in VIEWS}
                detail = '\n'.join(f"{VIEWS[v]} {item['detail']} {item.get('evidence', '')}" for v,item in observed.items())
                by_batch[batch].append(dict(check=check, id=rid, name=name, role=role, section=section, context=text,
                                            claim=claim, action=operation, focus=focus, status=status, records=observed))
                stats[status['function']] += 1
                features.append([check,name,batch,section,operation,claim,status['function'],detail])
                visuals.append([check,name,focus,*[status[v] for v in ('first','rear','front','observer','target','review')],rid if rid in code else '待核',detail])
                sync.append([check,name,*[status[v] for v in ('observer','target','ally','enemy','spectator','sync')],detail])
                if not observed:
                    result = '各项 NOT_TESTED'
                else:
                    result = '，'.join(VIEWS[v]+' '+s for v,s in status.items())+' '+detail
                lines.append(' | '.join(str(x).replace('|','｜').replace('\n',' ') for x in [check,section,operation,claim,result]))
        if stats['NOT_TESTED']+stats['BLOCKED']+stats['NEEDS_REVIEW']:
            gaps.append([rid,name,stats['NOT_TESTED'],stats['BLOCKED'],stats['NEEDS_REVIEW'],plan])
        if rid not in source:
            continue
        src = source[rid]
        camp = re.search(r'([\u4e00-\u9fff]{1,12}阵营|中立角色)', texts[rid].splitlines()[0])
        faction = camp[1] if camp else '待核'
        roster.append([rid,name,batch,role,src[3],kind,faction,len(lines),len(cases),plan,focus,f'roles/{rid}.md'])
        hints = code.get(rid) or ['待核对实现位置']
        for hint in hints:
            renders.append([rid,name,hint,'角色级索引。需逐分支对应方法和画面。'])
        doc = [f'# {rid} · {name}',f'{batch} · {kind} · {role} · 候选注册 ID {src[3]} · 文案阵营 {faction}',
               '## 专项对照',plan,focus,'## 本轮实机记录',
               *[f"- {run['case']} · {run['status']} · {run['detail']} · {run['evidence']}" for run in cases],
               '剧本结论仅适用于实际覆盖步骤。未复核分项保留原状态。' if cases else '暂无本轮剧本记录。',
               '## 原始说明',f'[{src[8]}](../../../../{src[7]})','~~~text\n'+texts[rid]+'\n~~~',
               *[f'[{key}](../../../../{where})\n\n~~~text\n{text}\n~~~' for key,where,text in extra[rid]],
               '## 机制与渲染代码线索',*[f'- {hint}' for hint in hints],
               '## 分项与证据',f'[完整断点及上下文](../matrix/{batch}.jsonl) · [工作簿](../audit.xlsx)',
               '按子编号核对功能、第一人称、F5 背面和正面、真实玩家、目标、队友、敌方、旁观、多端同步和视觉复核。下表按标点与条件自动拆分，需结合原文确认适用性。',
               '编号 | 章节 | 操作 | 待核对文案或规则 | 实际结果与证据\n---|---|---|---|---\n'+'\n'.join(lines),
               '## 缺陷与优化','见工作簿的缺陷汇总及表现优化建议。仅有实现线索的项目仍需实机复核。']
        save(ROLES / f'{rid}.md', '\n\n'.join(doc)+'\n')
    if set(reviews)-processed:
        raise ValueError('Unmapped check IDs '+str(set(reviews)-processed))
    for batch, rows in by_batch.items():
        save(MATRIX / (batch+'.jsonl'), ''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
        counts = Counter(row['status']['function'] for row in rows)
        progress.append([batch,len({r['id'] for r in rows}),len(rows),*[counts[k] for k in ('PASS','FAIL','BLOCKED','NEEDS_REVIEW','NOT_TESTED','N/A')],f'matrix/{batch}.jsonl'])
    summary.extend([['工作区模组', len(mods),'workspace.manifest.json'],['已加载',sum(m[5]=='是' for m in modules[1:]) if inventory or health else '待核','按 bridge.health 的模组 ID 核对，哈希来自 inventory.json'],
                    ['运行时注册角色',len(registered) if health else '待核','health.json 的 roles 去重，见注册核对。'],
                    ['角色清单条目', len(source),'含说明、覆写和公告。实际注册数另核 bridge.health。'],
                    ['角色批次',len({r[2] for r in data['角色场景'][1:]}),'每批最多 10 条。修饰符、组合、外观另列。'],
                    ['文案分项',len(data['文案分项'])-1,'按原清单编号保留'],['角色补充文案',len(data['文案对照'])-1,'含简述、公告及其他文案'],
                    ['剧本记录',len(live),'同一角色可有多条运行记录，见复测记录。'],['分支候选',len(processed),'含附加对照、阈值、修饰符、外观及组合。自动拆分需审查适用性。'],
                    ['技能及适用分支总数','待核','核对注册、同源实现和适用条件后再统计。文案、角色和用例数量不可替代。']])
    for key, label in VIEWS.items():
        counts = Counter(r['status'][key] for rows in by_batch.values() for r in rows)
        total = counts['PASS'] + counts['FAIL']
        rate = f'{counts["PASS"]/total:.1%}' if total else '无可计算分母'
        summary.append([label+'已判通过或失败',total,'，'.join(f'{s} {counts[s]}' for s in STATES)+'。通过率 '+rate])
    for tab in ('修饰符','联动专项','外观联动','剧本索引'):
        tabs[tab+'基线'] = ([max(18,min(70,max(len(v.encode('gb18030')) for v in col))) for col in zip(*data[tab])],data[tab])
    write_book(tabs)
    print(len(source),'roles,',len(processed),'candidate checks,',len(tabs),'sheets,',len(live),'live rows')


if __name__ == '__main__':
    main()

