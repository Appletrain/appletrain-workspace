"""Rebuild the 35-batch live checkpoint with Python 3 (standard library).

Run workbook.py after each batch. Inputs beside this file:
  health.json, inventory.json, evidence.zip, facts.jsonl, visual-cases.jsonl,
  visual-source.jsonl, reviews.jsonl, source/index.json,
  source/skills.json, defects.json and suggestions.json. All are optional.
Append a review per (check, view); the last decision wins, history is retained.
Required review fields: check, view, status, detail. PASS / FAIL also require
real_input=true, evidence (local file, optionally "file.zip 内 entry"), and
visual_review=true for every visual view. skill and render are optional.
For a narrower factual subtest of an existing claim, append a .F01 (or
other .Fnn) check with the isolated expectation in claim and steps in action.
The raw runner outcome never drives PASS. Review decisions override Solo facts.
The baseline XML reader, workbook formatting and original check IDs follow
audit-20261216/report.py. No historical observations are imported.
"""
from collections import Counter, defaultdict
from functools import cache
from hashlib import sha256
import json
from pathlib import Path
from itertools import product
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
    if len(batches) != 35 or max(batches.values()) > 10 or list(batches) != re.findall(r'^### ([a-z-]+-\d\d)$', md, re.M):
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
            links = []
            for i, row in enumerate(rows, 1):
                assert len(row) == len(cols), (name, i, row)
                cells, height = [], 2
                for j, (c, val, width) in enumerate(zip(cols, row, widths)):
                    value = str(val)
                    if i > 1 and (re.fullmatch(r'(?:roles/[A-Z0-9]+\.md|matrix/[a-z0-9-]+\.jsonl|(?:pictures|panels)/[A-Za-z0-9_-]+\.(?:jpg|json))', value)
                                  or (name=='本轮剧本' and j==3)):
                        if not (HERE / value).is_file():
                            raise ValueError(f'Missing workbook link {value}')
                        links.append((c+str(i), value))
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
            if links:
                xml.append('<hyperlinks xmlns:r="'+doc+'">')
                targets = []
                for k, (coord, value) in enumerate(links, 1):
                    xml.append(f'<hyperlink ref="{coord}" r:id="link{k}"/>')
                    targets.append(f'<Relationship Id="link{k}" Type="{doc}/hyperlink" Target="{value}" TargetMode="External"/>')
                xml.append('</hyperlinks>')
                out.writestr(f'xl/worksheets/_rels/sheet{n}.xml.rels',
                             f'<Relationships xmlns="{package}/relationships">'+''.join(targets)+'</Relationships>')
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


# Add separate IDs so references to existing assertions never shift.
def variants(code, section, raw):
    if code.startswith('X') or code.startswith('C'):
        return
    if section in ('公告与简述', '修饰符简述', '角色对照'):
        return
    if '｜' in raw and '金币' in raw:
        for item in raw.split('｜'):
            if '金币' in item:
                yield item.strip(' •'), '单独购买该项，核对扣款、到账、初始次数与物品模型'
    if re.search(r'主动|按下|按[ ]*[A-Z]|技能键|右键|左键|潜行[+＋]|点击头像', raw):
        for trial in ('按一次后再快速连按，与单次对照', '发动中切换物品栏再切回', '受控或沉默时尝试触发'):
            yield raw, trial+'，核对权限、次数、余额、冷却与提示'
    if '免疫' in raw:
        yield raw, '保持其他条件相同，让具备与不具备免疫的角色先后触发，比较实际效果'
    if re.search(r'仅.{0,12}可见|轮廓|描边|仅本人|透视|伪装|隐身|隐藏身份',raw):
        for who in ('队友', '敌对玩家', '旁观者'):
            yield raw, f'用独立客户端切换到{who}，记录提示、名牌、模型可见性及状态结束后的清理'
    if re.search(r'每局.{0,6}[一两二三\d]次|次数上限|一局仅|单局仅',raw):
        for trial in ('恰好用完次数','用尽后再试一次','新回合第一次触发'):
            yield raw, trial+'，比较剩余次数及副作用'
    if re.search(r'\d+\s*%',raw) and re.search(r'概率|几率|随机',raw):
        yield raw, '记录每次自然样本的条件、结果和总次数，按分支统计频率'
    if '冷却' not in raw and re.search(r'cd\s*\d|\d+\s*(?:s|秒)\s*cd', raw, re.I) and not re.search(r'\bCD\b',raw,re.I):
        for phase in ('前一刻','时','后一刻'):
            yield raw, '从实际起算事件计时，到期'+phase+'重试并记录剩余 tick'
    for threshold in dict.fromkeys(re.findall(r'(?:开局|人数|达到|至少|≥|>)\s*(\d+)\s*人',raw)):
        for count in range(max(1,int(threshold)-1),int(threshold)+2):
            yield raw, f'以 {count} 人自然开局，记录角色池、禁用项和分配结果'
    if '商店' in section and '金币' not in raw:
        for cost in re.findall(r'[（(](\d+)[)）]',raw):
            for bal in range(max(0,int(cost)-1),int(cost)+2):
                yield raw, f'先核对括号内金额，以 {bal} 金币在商店购买并记录余额、到账情况'


def combined():
    return {
        'X01': [f'{route}后第 {sec} 秒尝试附身' for route,sec in product(('自然转职','直接赋予'),(14,16,24,26))]
               + ['附身后计时是否暂停','自然满 30 秒','被驱逐','回合结束恢复镜头与外观'],
        'X02': ['余额低于 10','标记扣款 10','标记后目标静音','净化后操作旧头像','对照组单目标扣款 90','对照组奖励 40','对照组 5 秒冷却'],
        'X03': ['18 人局剩 8 人','剩 7 人转入对决','清除血仆','第三方控制','对决分胜负','对决超时','棕色标记可见性','白色轮廓清理'],
        'X04': ['绑定生成','复活有商店的平民','复活无商店的平民','旧 ID 载入','阵营识别','结算名单','回放皇冠'],
        'X05': [f'{feather}轻灵，速度为基准 {speed} 倍交会' for feather,speed in product(('有','无'),(1.19,1.2,1.21))],
        'X06': ['原生护盾对照','无盾受赠','赠送方收入','静止 5 秒','赠送方转职','受赠者观察落叶','第三方检查轮廓','赠送方 60 秒到期'],
        'X07': ['真尸对照','扫描前装死','扫描中解除','下一轮重新扫描','旁观者可见性','本体与假尸是否重叠'],
        'X08': [f'{d} 格，{state}' for d,state in product((4.9,5,5.1),('自然维持','封禁技能','离开范围'))],
        'X09': [f'{n} 人会议投给{role}' for n,role in product((24,25),('普通目标','呆呆鸟','政客'))],
        'X10': ['第 19 秒被第二名妖姬重施','重新计时至到期','中途死亡','重连','语音恢复','物品恢复','技能恢复','帽子与模型恢复'],
        'X11': [f'{v}，{gear}，{d} 格开灯' for v,gear,d in product(('原版','覆写'),('戴眼镜','不戴眼镜'),(4.99,5,5.01))]
               + ['仅戴眼镜不开灯','无眼镜不开灯','暗卫状态 20 秒窗口','夜视 30 秒窗口'],
        'X12': ['无装备基准','伊吹单独生效','蚁人单独生效','伊吹先施放','蚁人先施放','伊吹先到期','蚁人先到期','完全复原'],
        'C01': ['切换前基准','技能期间换装','恢复后切换','重连','新一局'],
        'C02': [' · '.join(values) for values in product(('酒狐','蚁人'),('弹簧帽','路障锥'),('转头','奔跑','缩放','复原'))],
        'C03': [' · '.join(values) for values in product(('无帽','橡果帽','外星触角'),('妖姬变形','图帕转实体','表演者回放'))]
    }


@cache
def archive_names(path):
    with ZipFile(path) as z:
        bad = z.testzip()
        if bad:
            raise ValueError(f'Broken archive member {bad}')
        return frozenset(z.namelist())


@cache
def evidence(value):
    name, _, member = value.partition(' 内 ')
    path = (HERE / name).resolve()
    if not path.is_relative_to(HERE) or not path.is_file() or not path.stat().st_size:
        raise ValueError('Missing evidence '+value)
    if member and member not in archive_names(path):
        raise ValueError('Missing archive member '+value)
    return name


def audit_log():
    latest, log = defaultdict(dict), []
    for name in ('facts.jsonl','visual-cases.jsonl','visual-source.jsonl','reviews.jsonl','judged-a.jsonl','judged-b.jsonl','judged-c.jsonl','visual-mod.jsonl'):
        path = HERE / name
        if not path.exists():
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            status, view = item['status'], item['view']
            if view not in VIEWS or status not in STATES or not item['detail'].strip():
                raise ValueError('Invalid review '+item['check'])
            if item.get('evidence'):
                path = evidence(item['evidence'])
                if item.get('transcript_sha256'):
                    with ZipFile(HERE / path) as z:
                        member = item['evidence'].partition(' 内 ')[2]
                        content = z.read(member)
                        if status in ('PASS','FAIL'):
                            reqs = z.read(member.rsplit('/',1)[0]+'/requests.jsonl')
                            if not any(q['id'] in item['steps'] and q['params']['args'].get('actor','self')=='self'
                                       and q['method'] in ('input.tap','input.hold','item.use','ui.click')
                                       for q in map(json.loads,reqs.splitlines())):
                                raise ValueError('Missing player input '+item['check'])
                    if sha256(content).hexdigest() != item['transcript_sha256']:
                        raise ValueError('Changed run since review '+item['check'])
                    ticks = {r['id']:r['result']['tick'] for r in map(json.loads,content.splitlines()) if 'result' in r}
                    if [ticks[n] for n in item['steps']] != item['ticks']:
                        raise ValueError('Tick mismatch '+item['check'])
            if status in ('PASS', 'FAIL'):
                if item.get('case','').startswith('probe_') or ' 内 survey_' in item.get('evidence',''):
                    if not (name.startswith('judged-') and view=='function' and item.get('transcript_sha256')
                            and item.get('steps') and item.get('ticks') and item.get('render')):
                        raise ValueError('No independently checked probe result '+item['check'])
                if not item.get('evidence') or item.get('real_input') is not True or item.get('mock') or item.get('injected'):
                    raise ValueError('Missing real evidence '+item['check'])
                if view != 'function' and item.get('visual_review') is not True:
                    raise ValueError('Visual review required '+item['check'])
            log.append(item)
            latest[item['check']][view] = item
    return latest, log


def reviewed_frames(log):
    """Count each visible frame once, even when reused by multiple decisions."""
    result = defaultdict(set)
    for item in log:
        if not item.get('visual_review') or not item.get('frame_index') or not item.get('reviewed_pairs'):
            continue
        name = evidence(item['frame_index'])
        pairs = optional(name, [])
        frames = {rec['file'] for n in item['reviewed_pairs'] for rec in pairs[n-1]}
        if len(frames) != item.get('reviewed_frames',len(frames)):
            raise ValueError('Reviewed count mismatch '+name)
        result[item['case']].update(frames)
    return result


def survey_sample(req, res, stage):
    data = res['result']['data']
    role = data.get('role_data') or {}
    skills = role.get('skills') or []
    slots = data.get('slots') or []
    controls = data.get('shop') or []
    return dict(step=req['id'], tick=res['result']['tick'], stage=stage,
                role=data.get('role',''), view=data.get('view',''),
                skills='、'.join(str(s.get('id',''))+' ('+str(s.get('cooldown',''))+')' for s in skills),
                slot=role.get('selected_skill',''), cooldown=role.get('cooldown',''),
                charges=role.get('charges',''), coins=data.get('coins',''), scale=data.get('scale',''),
                inventory='、'.join(f"{s['slot']} {s.get('name',s.get('id'))}×{s.get('count')}" for s in slots),
                message=data.get('actionbar') or '', screen=data.get('screen') or '',
                shop='、'.join(str(control) for control in controls))


def read_runs(entries, source, registered):
    """Verify scenario, assignments and inputs against the archived RPC data."""
    archive = HERE / 'evidence.zip'
    live = []
    if not archive.exists():
        return live
    ids = {row[3]:rid for rid,row in entries.items()}
    with ZipFile(archive) as z:
        for run in json.loads(z.read('index.json')):
            path = run['path']
            verdict = json.loads(z.read(path+'verdict.json'))
            scenario_file = z.read(path+'scenario.json')
            scenario = json.loads(scenario_file)
            cid = run['case']
            role = run['role']
            rid = ids.get(role)
            survey = path.startswith('survey_') or cid.startswith('probe_')
            if survey:
                match = re.match(r'probe_(R\d{3})',cid)
                if match and role in (source[match[1]][2],source[match[1]][3]):
                    rid = match[1]
            if rid is None:
                chosen = re.search(r'\b(R\d{3})\b|_(R\d{3})_', cid)
                rid = (chosen[1] or chosen[2]) if chosen else None
                if not rid or source[rid][3] != role:
                    raise ValueError(f'Unknown catalog ID {role} in {cid}')
            digest = sha256(json.dumps(scenario,sort_keys=True).encode()).hexdigest()
            if (verdict['mock'] or verdict['simulated_packages'] or digest != verdict['scenario_sha256']
                    or verdict['case_id'] != cid or verdict['role'] != role or run['status'] != verdict['status']):
                raise ValueError('Unverified case '+cid)
            registry = source[rid][3]
            assigned = active = touched = False
            before, after = None, None
            def records(filename):
                if path+filename not in z.namelist():
                    return []
                return [json.loads(row) for row in z.read(path+filename).splitlines()]
            requests = records('requests.jsonl')
            responses = records('responses.jsonl')
            samples = []
            skill_probes = {}
            stage = '赋职后'
            if len(requests) != len(responses) or len(requests) != run['requests']:
                raise ValueError('Incomplete transcript '+cid)
            for req, res in zip(requests,responses):
                if req['id'] != res['id']:
                    raise ValueError('Request mismatch '+cid)
                data = res.get('result',{}).get('data',{})
                if req['method'] == 'round.assign' and req['params']['args'].get('actor') == 'self':
                    assigned = registry in registered and registry == data.get('role')
                    active = assigned
                if req['method'] == 'case.reset':
                    assigned = active = False
                if req['method'] == 'probe.read':
                    if survey and 'result' in res and stage != '清理':
                        samples.append(survey_sample(req, res, stage))
                    if 'role' in data:
                        active = assigned and data.get('role') == registry
                        if active:
                            for skill in (data.get('role_data') or {}).get('skills',[]):
                                if skill.get('id'):
                                    skill_probes.setdefault(skill['id'],req['id'])
                    if 'scale' in data:
                        if before is None and active:
                            before = data['scale']
                        after = data['scale']
                if (active and req['id'] in run['inputs'] and 'result' in res
                        and req['params']['args'].get('actor','self')=='self'):
                    touched = True
                if req['method']=='input.tap':
                    stage = req['id']+' '+'+'.join(req['params']['args']['keys'])
                if req['method']=='ui.open':
                    stage = req['id']+' UI '+str(req['params']['args'].get('screen'))
                if req['method']=='case.reset' and samples:
                    stage = '清理'
            details = [f"清理 {run['clean']}，请求 {len(requests)}，输入 {len(run['inputs'])}，剧本帧 {run['frames']}"]
            if run['machine']=='Host':
                details.append(f"A/B 采样 {run['host']}/{run['observer']}")
            if run['fixtures']:
                details.append('前置写入 '+'、'.join(run['fixtures']))
            if before is not None:
                details.append(f'首尾缩放 {before} → {after}')
            if run['findings']:
                details.append(' / '.join(str(x[1]) for x in run['findings'])[:600])
            if run['exceptions']:
                details.append(' / '.join(run['exceptions'])[:300])
            preview, index = '', ''
            raw_count = sample_count = pair_count = 0
            max_delta = ''
            if run['machine']=='Host':
                raw = {r['file']:r['game_tick'] for who in ('host','observer') for r in records(who+'.jsonl')}
                raw_count = len(raw)
                candidate = 'pictures/'+cid
                pairs = optional(candidate+'.json',[])
                if pairs and (HERE/(candidate+'.jpg')).is_file():
                    preview, index = candidate+'.jpg', candidate+'.json'
                    if any(raw.get(r['file'])!=r['game_tick'] for pair in pairs for r in pair):
                        raise ValueError('Frame index drift '+cid)
                    sample_count = len({r['file'] for pair in pairs for r in pair})
                    pair_count = len(pairs)
                    max_delta = max(abs(a['game_tick']-b['game_tick']) for a,b in pairs)
            live.append(dict(**run, id=rid, registry=registry, touched=touched, before=before, after=after, survey=survey,
                             scenario_file_hash=sha256(scenario_file).hexdigest(), samples=samples, skill_probes=skill_probes,
                             evidence='evidence.zip 内 '+path+'verdict.json',detail='。'.join(details),
                             digest=digest, preview=preview,index=index,raw_count=raw_count,sample_count=sample_count,
                             pair_count=pair_count,max_delta=max_delta))
    return live


def faction(name, text):
    start = text.strip().splitlines()
    head = start[0]
    if '｜' in head:
        return re.split('[（(]',head.split('｜')[1])[0]
    for line in start[:3]:
        match = re.search(r'((?:独立|特殊|杀手方?|好人方?|纯)?中立(?:角色|阵营)?|(?:警长|警察|好人|平民|杀手|恶人|坏人|乘客)阵营)',line)
        if match and (line == head or name == head or re.match(r'你是|^\S{0,5}阵营|^【介绍】',line)):
            return match[0]
    return '待核'


# Registration lines checked against the workspace snapshot where descriptions
# omit the camp. Ignore unrelated references to other factions in appendices.
CAMPS = {
    'R209': ('中立', 38, 'setNeutrals(true)'),
    'R213': ('杀手侧对决者', 79, 'false, true,'),
    'R214': ('非杀手对决者，中立标志待核', 84, 'false, false,'),
    'R220': ('杀手', 77, '.killer()'),
    'R221': ('杀手', 109, '.killer()'),
    'R234': ('杀手', 99, 'false, true,'),
    'R236': ('平民', 117, 'true, false,'),
    'R243': ('中立', 72, '.neutral()'),
    'R244': ('安德森侧，默认中立', 103, 'RoleFactionProfile.builder().build()'),
    **{f'R{n}': ('安德森侧，默认中立', 271, 'RoleFactionProfile.builder().build()') for n in range(245, 250)},
    'R252': ('中立', 197, '.neutral()'),
    'R257': ('平民', 80, '.innocent()'),
    'R260': ('平民', 44, '.innocent()'),
    'R268': ('好人侧警长', 131, '.vigilanteTeam()'),
    'R271': ('平民', 100, '.innocent()'),
    'R272': ('杀手', 90, '.killer()'),
    'R274': ('杀手', 75, '.killer()'),
    'R276': ('转化前中立', 31, 'false,'),
}


def registration_camp(rid, hints):
    label, line, anchor = CAMPS[rid]
    for hint in hints:
        found = re.search(r'(mods/[^ ]+\.java):\d+', hint)
        if not found:
            continue
        path = found[1]
        lines = (ROOT / path).read_text(encoding='utf-8').splitlines()
        if line > len(lines) or anchor not in lines[line-1]:
            continue
        hints.append(f'静态阵营 {label} · {path}:{line}')
        if '默认中立' in label or rid == 'R276':
            hints.append('默认阵营推导 · NormalRole.<init> · mods/star-rail-express/src/main/java/io/wifi/starrailexpress/api/NormalRole.java:9')
        if rid == 'R244':
            hints.append('默认阵营参数 · AndersonLurkingDisguiseRobotRole.<init> · mods/qihai/src/main/java/io/qihai/role/AndersonLurkingDisguiseRobotRole.java:37')
        if rid in {f'R{n}' for n in range(245,250)}:
            hints.append('默认阵营参数 · ArFalconRole.<init> · mods/qihai/src/main/java/io/qihai/role/falcon/ArFalconRole.java:39')
        if rid == 'R214':
            hints.append('WesternCowboyRole 直接继承 SRERole，中立标志需另查 · mods/train-double-kghua/src/main/java/com/cowboymod/WesternCowboyRole.java:10')
        return label+'（源码）'
    return '待核'


@cache
def source_length(path):
    return len((ROOT / path).read_bytes().splitlines())


def code_link(hint):
    def anchor(match):
        path, num = match.groups()
        if not 1 <= int(num) <= source_length(path):
            raise ValueError('Invalid source line '+match[0])
        return f'[{path}:{num}](../../../../{path}#L{num})'
    return re.sub(r'(mods/[a-zA-Z_0-9./-]+\.java):(\d+)', anchor, hint)


def make_tasks(data, entries, comparison):
    tasks, texts, extra = defaultdict(list), {}, defaultdict(list)
    for rid, _, _, _, _, plan, focus, *_ in entries.values():
        tasks[rid].append((rid+'-S', '角色对照', focus, plan))
    for src in data['角色来源'][1:]:
        texts[src[0]] = original(*src[7:])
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
        descriptions = []
        for path in r[-1].splitlines():
            for key, text in resource(path)[0].items():
                if 'modifier' not in key or not re.search(r'\.'+re.escape(r[3])+r'(?:\.(simple|description))?$',key):
                    continue
                comparison.append([k, key, text, path])
                if key.startswith('announcement.'):
                    tasks[k].append((k+'-B'+str(len(tasks[k])), '公告与简述', text, '核对修饰符公告'))
                elif key.endswith('.description'):
                    descriptions.append((k+'-D'+str(len(descriptions)+1), '修饰符简述', text, '核对修饰符补充描述'))
        tasks[k].extend(descriptions)
        entries[k] = [k, r[1], 'modifiers', r[2]+':'+r[3], '修饰符', r[4], r[4]]
    for r in data['联动专项'][1:]:
        tasks[r[0]].append((r[0], '组合', r[4], r[3]))
        entries[r[0]] = [r[0], r[1], 'cross', r[2], '组合', r[3], r[5]]
    for r in data['外观联动'][1:]:
        tasks[r[0]].append((r[0], '外观', r[3], r[2]))
        entries[r[0]] = [r[0], r[1], 'cosmetics', r[1], '外观', r[2], r[3]]
    return tasks, texts, extra


def main():
    data = read_book()
    MATRIX.mkdir(exist_ok=True)
    ROLES.mkdir(exist_ok=True)
    inventory = {m['id']: m for m in optional('inventory.json', [])}
    health = optional('health.json', {})
    registered = set(health.get('roles', []))
    mods = json.loads((ROOT / 'workspace.manifest.json').read_text(encoding='utf-8'))['mods']
    code = optional('source/review.json', {}) | optional('source/index.json', {})
    skills = defaultdict(list)
    for skill in optional('source/skills.json', []):
        skills[skill['rid']].append(skill)
    defects, suggestions = optional('defects.json', []), optional('suggestions.json', [])
    reviews, log = audit_log()
    inspected = reviewed_frames(log)
    subtests = defaultdict(dict)
    for item in log:
        num, suffix = item['check'].rsplit('.',1)
        if re.fullmatch(r'F\d{2,}', suffix) and item.get('claim') and item.get('action'):
            value = item['claim'], item['action']
            if subtests[num].setdefault(suffix,value) != value:
                raise ValueError('Changed assertion '+item['check'])
    entries = {r[0]: r for r in data['角色场景'][1:]}
    source = {r[0]: r for r in data['角色来源'][1:]}
    live = read_runs(entries, source, registered)
    specialty = [r for r in live if not r['survey']]
    surveys = [r for r in live if r['survey']]
    baseline = {row[1]:(row[0],row[4]) for row in data['剧本索引'][1:]}
    reproduced = {r['case']:(r['role'],r['scenario_file_hash']) for r in specialty
                  if r['machine']=='Solo' and r['case'] in baseline}
    different = sorted(cid for cid, fingerprint in reproduced.items() if fingerprint != baseline[cid])
    missing = sorted(set(baseline)-set(reproduced))
    by_batch = defaultdict(list)
    tabs = {}
    def table(name, header, widths):
        rows = [header.split()]
        tabs[name] = (widths, rows)
        return rows
    summary = table('总体进度', '项目 数量 口径或来源', [32, 19, 95])
    modules = table('模组清单', '仓库 FabricID manifest版本 构建 本地版本 是否加载 本地SHA-256 提交 工作树修改 Host核对 B核对 Solo核对 本地运行包 源码SHA-256', [26,25,20,10,20,16,70,48,15,18,18,18,55,70])
    roster = table('角色清单', '编号 名称 批次 所属模组 目录ID 候选注册ID 类型 阵营线索 分支候选 剧本记录数 实机专项操作 检查重点 详细报告', [12,20,26,26,38,38,14,28,14,14,58,57,23])
    features = table('技能功能测试', '子编号 名称 批次 章节 操作与对照 原文或核对规则 功能 实际记录与证据', [21,20,26,28,54,66,19,60])
    visuals = table('第三人称表现', '子编号 名称 观察重点 第一人称 F5背面 F5正面 真实玩家 目标 视觉复核 实现索引 证据与结论', [21,20,56,19,19,19,19,19,19,24,60])
    sync = table('多客户端同步', '子编号 名称 真实玩家 目标 队友 敌方 旁观 同步 证据与结论', [21,20,19,19,19,19,19,19,60])
    named = table('具名技能声明', '编号 名称 模组 清单候选ID 技能标识 类型 源码位置 功能 第一人称 F5背面 F5正面 真实玩家 目标 同步 视觉复核 已关联分项 处理方法 声明参数', [12,20,26,42,45,22,90,22,22,22,22,22,22,22,22,45,86,48])
    history = table('分项裁决', '子编号 视角 状态 详情 证据 具名技能 实现线索 玩家输入 视觉复核 当前 剧本 配对图索引 已看配对编号 操作步骤 探针tick', [22,16,22,80,55,42,62,15,15,12,35,48,52,42,42])
    renders = table('渲染实现方式', '编号 名称 角色或分支源码线索 归属与限制', [12,20,114,48])
    table('缺陷汇总', '编号 严重度 模组 角色 触发与复现 预期 实际 证据 代码位置 原因 修复建议 复测', [14,12,22,17,40,34,34,50,52,30,30,22])
    table('表现优化建议', '编号 角色 技能 建议 依据 优先级', [18,20,26,60,60,18])
    gaps = table('阻塞与未覆盖项目', '编号 名称 未测功能数 阻塞功能数 待核功能数 后续工作 当前限制', [14,20,14,14,14,76,79])
    runs = table('复测记录', '编号 客户端 剧本 原始状态 证据 结果与限制 赋职后输入 初始缩放 末次缩放 配对图 剧本规范哈希 帧索引 连续帧数 采样对数 采样去重帧数 已看去重帧数 最大tick差 类型', [12,14,36,20,60,85,18,14,14,42,70,44,15,14,18,18,14,16])
    measurements = table('筛查读数', '编号 剧本 步骤 tick 上一操作 角色 探针视角 背包 金币 缩放 技能与冷却 选中索引 角色冷却 充能 动作栏文本 界面 商店列表 实机记录',
                         [12,24,11,11,24,38,16,50,12,12,48,12,12,12,48,44,66,52])
    panel_index=optional('panels/index.json',{})
    panel_reports={}
    panel_text=defaultdict(list)
    visual_checks=table('筛查画面复核','角色 剧本 第一人称 F5背面 F5正面 背包 局限 证据 行号',[12,26,48,48,48,48,55,50,10])
    for file in sorted(HERE.glob('panel-?.jsonl')):
        for line in file.read_text().splitlines():
            a=json.loads(line)
            cid=a['case']
            assert cid not in panel_reports
            panel_reports[cid]=a
    for run in surveys:
        cid=run['case']
        if cid in panel_index:
            entry=panel_index[cid]
            img='panels/'+entry['panel']
            assert (HERE/img).exists() and entry['path']==run['path']
            label=f"[筛查配图第 {entry['row']} 行](../{img})"
            obs=panel_reports.get(cid,{})
            notes=[obs.get(k,'未复核') for k in ('first','rear','front','inventory','note')]
            visual_checks.append([run['id'],cid,*notes,img,entry['row']])
            panel_text[run['id']].append(f"- {cid} · {label} · "+' · '.join(t+' '+n for t,n in zip(('本人','背面','正面','背包','限制'),notes)))
        for sample in run['samples']:
            measurements.append([run['id'],run['case']]+[sample[key] for key in
                                 ('step','tick','stage','role','view','inventory','coins','scale','skills','slot',
                                  'cooldown','charges','message','screen','shop')]
                                + ['evidence.zip 内 '+run['path']+'responses.jsonl'])
    progress = table('批次进度', '批次 条目 对照与分支候选 功能通过 失败 阻塞 待核 未测 不适用 矩阵 Host剧本数 Solo剧本数 赋职后输入ID数 已裁决F5正背面 已裁决观察端 已看配对帧 筛查计划 筛查记录', [28,12,20,14,14,14,14,14,14,48,16,16,18,19,18,16,14,14])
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
    deployed = optional('actual.json',{}) | {'Solo':optional('solo_actual.json',{})}
    for m in mods:
        info = inventory.get(m['id'], {})
        loaded = m['mod_id'] in health['mods'] if 'mods' in health else info.get('loaded')
        hashes = []
        for machine in ('Host','B','Solo'):
            actual = deployed.get(machine,{}).get(m['mod_id'],{})
            equal = all(actual.get(key)==info.get(key) for key in ('sha256','version'))
            hashes.append('待核' if not info or not actual else ('版本与哈希一致' if equal else '版本或哈希不符'))
        modules.append([m['id'], m['mod_id'], m['version'], str(m.get('build', True)), info.get('version', ''),
                        {True:'是', False:'否'}.get(loaded, '待核'), info.get('sha256', ''),info.get('commit',''),str(info.get('dirty','')),
                        *hashes,info.get('file',''),info.get('source_sha256','')])
    tasks, texts, extra = make_tasks(data, entries, comparison)
    tabs['缺陷汇总'][1].extend(defects)
    tabs['表现优化建议'][1].extend(suggestions)
    if len(set(d[0] for d in defects)) != len(defects) or any(d[1] not in ('P0','P1','P2','P3') for d in defects):
        raise ValueError('Invalid defect ID or severity')
    for row in live:
        if row['id'] not in entries:
            raise ValueError('Unmapped case '+row['case'])
        evidence(row['evidence'])
        runs.append([row[k] for k in ('id', 'machine', 'case', 'status', 'evidence', 'detail')]
                    + ['是' if row['touched'] else '否',row['before'] or '',row['after'] or '',row['preview'],row['digest'],
                       row['index'],row['raw_count'],row['pair_count'],row['sample_count'],len(inspected.get(row['case'],())),row['max_delta'],
                       '筛查' if row['survey'] else '专项'])
    for item in log:
        history.append([item['check'], VIEWS[item['view']], item['status'], item['detail'],
                        *[str(item.get(k,'')) for k in ('evidence','skill','render','real_input','visual_review')],
                        '是' if reviews[item['check']][item['view']] is item else '否',
                        *[str(item.get(k,'')) for k in ('case','frame_index','reviewed_pairs','steps','ticks')]])
    scenarios = table('本轮剧本', '编号 批次 剧本编号 位置 SHA-256 类型 归档内容核对', [12,28,44,76,70,12,30])
    plans = Counter()
    executed = Counter()
    survey_plan = Counter()
    for folder, typ in [('scenarios','专项'),('screening','筛查')]:
        for batch in dict.fromkeys(r[2] for r in entries.values()):
            for path in sorted((HERE / folder / batch).glob('*.json')):
                obj = json.loads(path.read_text(encoding='utf-8'))
                cid = obj['case_id']
                matches = [r[0] for r in entries.values() if r[2] == batch
                           and (r[3] == obj.get('role') or re.search(rf'_{r[0]}(?:_|$)',cid))]
                plans[typ] += 1
                if typ=='筛查':
                    survey_plan[batch] += 1
                archived = [r for r in live if r['case']==cid]
                digest = sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()
                same = sum(r['digest']==digest for r in archived)
                executed[typ] += bool(same)
                check = f'归档 {len(archived)} 份，内容相同 {same} 份' if archived else '暂无归档'
                scenarios.append(['、'.join(matches),batch,cid,path.relative_to(HERE).as_posix(),sha256(path.read_bytes()).hexdigest(),typ,check])
    combinations = combined()
    processed = set()
    for rid, row in entries.items():
        _, name, batch, role, kind, plan, focus = row[:7]
        cases = [run for run in live if run['id'] == rid]
        stats = Counter()
        lines, decisions = [], []
        for num, section, text, instruction in tasks[rid]:
            probes = [(f'{j:02d}', c, op) for j,(c,op) in enumerate(checks(section,text),1)]
            probes += [(f'B{j:02d}', c, op) for j,(c,op) in enumerate(variants(num,section,text),1)]
            probes += [(f'K{j:02d}', text, op) for j,op in enumerate(combinations.get(num,[]),1)]
            probes += [(k,c,op) for k,(c,op) in sorted(subtests.get(num,{}).items())]
            for suffix, claim, operation in probes:
                check = f'{num}.{suffix}'
                if check in processed:
                    raise ValueError('Duplicate '+check)
                processed.add(check)
                if instruction and not suffix.startswith('F'):
                    operation = instruction.rstrip('。')+'。'+operation
                observed = reviews.get(check, {})
                status = {v: observed.get(v, {}).get('status', 'NOT_TESTED') for v in VIEWS}
                detail = '\n'.join(f"{VIEWS[v]} {item['status']} {item['detail']} {item.get('evidence', '')}" for v,item in observed.items())
                by_batch[batch].append(dict(check=check, id=rid, name=name, role=role, section=section, context=text,
                                            claim=claim, action=operation, focus=focus, status=status, records=observed))
                stats[status['function']] += 1
                decisions.extend(observed.values())
                methods = sorted({item['render'] for item in observed.values() if item.get('render')})
                for method in methods:
                    renders.append([check, name, method, '分项裁决提供的实现'])
                features.append([check,name,batch,section,operation,claim,status['function'],detail])
                visuals.append([check,name,focus,*[status[v] for v in ('first','rear','front','observer','target','review')],
                                check if methods else rid+' 线索' if rid in code else '待核',detail])
                sync.append([check,name,*[status[v] for v in ('observer','target','ally','enemy','spectator','sync')],detail])
                result = detail or '各项 NOT_TESTED'
                lines.append(' | '.join(str(x).replace('|','｜').replace('\n',' ') for x in [check,section,operation,claim,result]))
        limits = [i['check']+' '+i['detail'] for i in decisions if i['status']=='BLOCKED']
        if rid in source and health and source[rid][3] not in registered:
            limits.append('health.json 未列出候选 ID '+source[rid][3]+'，常规赋职受阻，须另核别名或可用模式。')
        if kind == '覆写':
            limits.append('必须分别验证基线与启用覆写后的行为。')
        if stats['NOT_TESTED']+stats['BLOCKED']+stats['NEEDS_REVIEW'] or limits:
            gaps.append([rid,name,stats['NOT_TESTED'],stats['BLOCKED'],stats['NEEDS_REVIEW'],plan,'\n'.join(limits)])
        if rid not in source:
            for hint in code.get(rid, []):
                renders.append([rid,name,hint,'联动静态证据'])
            continue
        src = source[rid]
        camp = faction(name, texts[rid])
        mod = src[7].split('/')[1]
        peers = [x for x in mapping[src[3]] if x!=rid]
        hints = list(code.get(rid) or ['待核对实现位置'])
        if rid in CAMPS:
            camp = registration_camp(rid, hints)
        elif kind == '覆写' and rid != 'R226' and len(peers)==1:
            peer = peers[0]
            camp = peer+' 文案 '+faction(entries[peer][1], texts[peer])
        roster.append([rid,name,batch,mod,role,src[3],kind,camp,len(lines),len(cases),plan,focus,f'roles/{rid}.md'])
        for hint in hints:
            renders.append([rid,name,hint,'角色级索引。需逐分支对应方法和画面。'])
        for skill in skills[rid]:
            linked = [item for item in decisions if item.get('skill') == skill['skill']]
            results = []
            for v in ('function','first','rear','front','observer','target','sync','review'):
                counts = Counter(i['status'] for i in linked if i['view']==v)
                results.append('，'.join(f'{s} × {n}' for s,n in counts.items()) or 'NOT_TESTED')
            named.append([rid,name,mod,src[3],skill['skill'],skill['kind'],skill['source'],*results,
                          '、'.join(sorted({i['check'] for i in linked})), '\n'.join(skill.get('handler',[])),
                          json.dumps(skill.get('options',{}),ensure_ascii=False)])
        membership = '待核' if not health else ('已登记' if src[3] in registered else '候选未命中，需核别名、模式及条件注册')
        related = '、'.join(f'[{x}]({x}.md)' for x in peers)
        old = [i for i in log if i['check'].startswith(rid+'-') and reviews[i['check']][i['view']] is not i]
        doc = [f'# {rid} · {name}',f'{batch} · {mod} · {kind} · {role} · 候选注册 ID {src[3]}（{membership}）· 阵营线索 {camp}',
               *([f'共用候选 ID 的文案有 {related}。开关、替换实现和预期分别验收。'] if peers else []),
               '## 专项对照',plan,focus,'## 本轮实机记录',
               *[f"- {r['machine']} · {'筛查' if r['survey'] else '专项'} · {r['case']} · 原始 {r['status']} · {r['detail']} · [证据包](../evidence.zip) 内 {r['path']}"+
                 (f" [配对图](../{r['preview']}) [帧索引](../{r['index']})" if r['preview'] else '') for r in cases],
               *[f"- {r['case']} · 角色探针中的技能 ID（首次读到的步骤） · "+
                 '、'.join(f"{skill}（{step}）" for skill,step in r['skill_probes'].items()) for r in cases if r['skill_probes']],
               *[f"- 筛查 {r['case']} {s['step']} · {s['stage']} · {s['role']} · "+
                 (f"背包 {s['inventory'] or '未列出'}，技能（冷却）{s['skills'] or '未列出'}" if s['stage']=='赋职后'
                  else f"选中索引 {s['slot']}，角色冷却 {s['cooldown']}，动作栏 {s['message'] or '无'}，界面 {s['screen'] or '无'}")
                 for r in cases for s in r['samples'] if not ' UI ' in s['stage']],
               *panel_text[rid],
               '筛查仅记录探针返回值，动作栏可能延续上一提示。剧本结论仅适用于实际覆盖步骤。只有逐项裁决计入通过率。' if cases else '暂无本轮剧本记录。',
               *[f"- {i['check']} · {VIEWS[i['view']]} · {i['status']} · {i['detail']}"+
                 (f" · [{i['evidence']}]({('../'+evidence(i['evidence']))})" if i.get('evidence') else '') for i in decisions],
               *(['## 此前的分项裁决','同一编号与视角保留各次记录，统计采用当前裁决。'] if old else []),
               *[f"- {i['check']} · {VIEWS[i['view']]} · {i['status']} · {i.get('case','')} · {i['detail']} · {i.get('evidence','')}" for i in old],
               '## 原始说明',f'[{src[8]}](../../../../{src[7]})','~~~text\n'+texts[rid]+'\n~~~',
               *[f'[{key}](../../../../{where})\n\n~~~text\n{text}\n~~~' for key,where,text in extra[rid]],
               '## 机制与渲染代码线索',
               *[f"- {s['skill']} · {s['kind']} · {code_link(s['source'])}"+
                 (' · '+'、'.join(map(code_link,s['handler'])) if s.get('handler') else '') for s in skills[rid]],
               *[f'- {code_link(hint)}' for hint in hints],*[f"- {i['check']} · {code_link(i['render'])}" for i in decisions if i.get('render')],
               '## 分项与证据',f'[完整断点及上下文](../matrix/{batch}.jsonl) · [工作簿](../audit.xlsx)',
               '功能、第一人称、F5 背面和正面、真实玩家、目标、队友、敌方、旁观、多端同步和视觉复核分别记录。未列出的视角为 NOT_TESTED。下表按文案和条件拆分，适用性待复核。',
               '编号 | 章节 | 操作 | 待核对文案或规则 | 实际结果与证据\n---|---|---|---|---\n'+'\n'.join(lines),
               '## 缺陷与优化','见工作簿的缺陷汇总及表现优化建议。仅有实现线索的项目仍需实机复核。',
               *[' · '.join(str(v) for v in d) for d in defects if d[2] == mod and (name in d[3] or rid in d[3])],
               *[' · '.join(str(v) for v in d) for d in suggestions if name in d[1] or rid in d[1]]]
        save(ROLES / f'{rid}.md', '\n\n'.join(doc)+'\n')
    if set(reviews)-processed:
        raise ValueError('Unmapped check IDs '+str(set(reviews)-processed))
    for batch, rows in by_batch.items():
        save(MATRIX / (batch+'.jsonl'), ''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
        counts = Counter(row['status']['function'] for row in rows)
        ids = {r['id'] for r in rows}
        batch_runs = [r for r in specialty if r['id'] in ids]
        progress.append([batch,len(ids),len(rows),*[counts[k] for k in ('PASS','FAIL','BLOCKED','NEEDS_REVIEW','NOT_TESTED','N/A')],f'matrix/{batch}.jsonl',
                         sum(r['machine']=='Host' for r in batch_runs),sum(r['machine']=='Solo' for r in batch_runs),
                         len({r['registry'] for r in batch_runs if r['touched']}),
                         sum(all(r['status'][v] in ('PASS','FAIL') for v in ('front','rear')) for r in rows),
                         sum(r['status']['observer'] in ('PASS','FAIL') for r in rows),
                         sum(len(inspected.get(cid,())) for cid in {r['case'] for r in batch_runs}),
                         survey_plan[batch],sum(r['id'] in ids for r in surveys)])
    reviewed = [i for group in reviews.values() for i in group.values() if i['status'] in ('PASS','FAIL')]
    decided_roles = sorted({i['check'][:4] for i in reviewed if i['check'].startswith('R') and i['view']=='function'})
    functional = {i['check'] for i in reviewed if i['view']=='function'}
    declared = {(r[0],r[4]) for r in named[1:]}
    linked = {(i['check'][:4],i['skill']) for i in reviewed if i.get('skill') and i['view']=='function'}
    touched = sorted({r['registry'] for r in specialty if r['touched']})
    any_inputs = sorted({r['registry'] for r in live if r['touched']})
    observed_skills = defaultdict(list)
    for run in live:
        for skill, step in run['skill_probes'].items():
            observed_skills[(run['registry'],skill)].append((run,step))
    live_skills = table('运行时技能', '注册ID 技能ID 涉及编号 来源 工作区具名声明 对应可判定功能子项 首个探针 步骤 归档',
                        [46,52,22,22,44,54,40,14,62])
    judged_runtime = 0
    for (role_id,skill), probes in sorted(observed_skills.items()):
        first, step = probes[0]
        ids = {r['id'] for r,_ in probes}
        resolved = sorted(i['check'] for i in reviewed if i['view']=='function' and i.get('skill')==skill
                          and i['check'][:4] in ids)
        judged_runtime += bool(resolved)
        live_skills.append([role_id,skill,'、'.join(sorted(ids)),
                            '、'.join(sorted({'筛查' if r['survey'] else r['machine'] for r,_ in probes})),
                            '、'.join(rid for rid in mapping[role_id] if (rid,skill) in declared) or '未匹配',
                            '、'.join(resolved),first['case'],step,'evidence.zip 内 '+first['path']+'responses.jsonl'])
    stats = dict(mods=len(mods),loaded=sum(m[5]=='是' for m in modules[1:]) if health else None,
                 touched_including_surveys=any_inputs,untouched_registered=sorted(registered-set(any_inputs)),
                 observed_skill_pairs=len(observed_skills),observed_skill_ids=len({skill for _,skill in observed_skills}),
                 observed_skill_pairs_with_decisions=judged_runtime,
                 touched=touched,machines={},review_rows=len(log),batches_with_runs=sum(bool(r[10] or r[11]) for r in progress[1:]),
                 f5_both_decided=sum(r[13] for r in progress[1:]),
                 reviewed_frames=sum(len(v) for v in inspected.values()),
                 sampled_frames=sum(r['sample_count'] for r in live),raw_pair_frames=sum(r['raw_count'] for r in live),
                 preview_cases=sum(bool(r['sample_count']) for r in live),
                 reviewed_cases={cid:len(v) for cid,v in inspected.items()},
                 registered=len(registered) if health else None,
                 unmatched=[rid for rid,s in source.items() if s[3] not in registered] if health else None,
                 entries=len(source),batches=len({r[2] for r in data['角色场景'][1:]}),
                 claims=len(data['文案分项'])-1,extra=len(data['文案对照'])-1,
                 modifiers=len(data['修饰符'])-1,combinations=len(data['联动专项'])-1,cosmetics=len(data['外观联动'])-1,
                 scenarios=plans['专项'],archived_scenarios=executed['专项'],
                 survey_plans=plans['筛查'],archived_survey_plans=executed['筛查'],
                 runs=len(live),special_runs=len(specialty),
                 baseline_scenarios=dict(total=len(baseline),matched=len(reproduced)-len(different),missing=missing,changed=different),
                 survey_samples=len(measurements)-1,
                 run_entries=len({r['id'] for r in specialty if r['id'] in source}),
                 declared_skills=len(declared),linked_functional_declarations=len(linked & declared),
                 functional_entries=decided_roles,candidates=len(processed),functional_decisions=len(functional),
                 confirmed_defects={p:sum(d[1]==p for d in defects) for p in ('P0','P1','P2','P3')},
                 views={},batch_candidates={k:len(rows) for k,rows in by_batch.items()})
    stats['decided_registry_ids']=sorted(set(source[rid][3] for rid in decided_roles if source[rid][3] in registered))
    stats['survey_reviewed_frames']=sum(len(panel_index[c]['frames']) for c in panel_reports)
    stats['survey_reviewed_cases']=len(panel_reports)
    summary.extend([
        ['筛查配图已看帧',stats['survey_reviewed_frames'],'仅做可见现象记录，四帧观察不用于判定技能通过。'],
        ['工作区模组', len(mods),'workspace.manifest.json'],
        ['实机已加载',stats['loaded'] if health else '待核','按 bridge.health 的模组 ID 核对，哈希来自 inventory.json'],
        ['运行时注册角色',stats['registered'] if health else '待核','health.json 的 roles 去重，见注册核对。'],
        ['角色清单条目',len(source),'说明、覆写和公告。多个条目可能指向同一注册 ID。'],
        ['角色批次',stats['batches'],'每批最多 10 条。附加的修饰符、组合、外观分别列出。'],
        ['文案分项',stats['claims'],'按原清单编号保留'],['角色补充文案',stats['extra'],'简述、公告及其他文案'],
        ['附加对照组',stats['modifiers']+stats['combinations']+stats['cosmetics'],
         f"修饰符 {stats['modifiers']}，组合 {stats['combinations']}，外观 {stats['cosmetics']}"],
        ['本轮本地专项剧本',stats['scenarios'],f"本地文件与本次实机归档内容匹配 {stats['archived_scenarios']} 份。原始状态见复测记录。"],
        ['本轮本地筛查剧本',stats['survey_plans'],f"本地文件与本次实机归档内容匹配 {stats['archived_survey_plans']} 份。筛查状态不计通过，仅另附逐步核验的独立断言计入。"],
        ['原剧本匹配',len(reproduced)-len(different),f"仅核对 Solo 本轮归档与基线 {len(baseline)} 项的 case_id、目录 ID 和剧本文件 SHA-256。缺失 {len(missing)}，不符 {len(different)}。"],
        ['筛查读数',len(measurements)-1,'专项以外的单端探针。动作栏可能残留，界面或技能列表不能证明技能成功。仅由独立裁决计入分支通过率。'],
        ['本轮运行记录',len(live),f"含专项 {len(specialty)} 份，涉及 {stats['run_entries']} 条角色记录。另有筛查 {len(surveys)} 份。"],
        ['专项确认赋职后有输入',len(touched),'实机注册 ID 去重。按本人赋职成功且相应角色有已响应的输入计，不能推断技能效果。'],
        ['含筛查赋职后有输入',len(any_inputs),'合并专项和筛查后按实机注册 ID 去重，仅代表触达。'],
        ['已看配对帧',stats['reviewed_frames'],f'按配对图索引和已看编号去重，共 {len(inspected)} 份剧本。缩略图复核不能推定所有视角通过。'],
        ['裁决记录',len(log),'复测历史见分项裁决。同一子编号、同一视角以当前行统计。'],
        ['角色已有功能裁决',len(decided_roles),'至少一条功能断言有实机通过或失败证据，未判定整角通过。'],
        ['具名技能声明',len(declared),'按清单条目和源码技能 ID 去重。未关联的被动、道具与特殊机制另查文案分项。'],
        ['已有功能裁决的声明',len(linked & declared),'仅统计明确关联技能 ID 的已裁决功能子编号。'],
        ['实机探针所列技能',len(observed_skills),f"按注册角色及技能 ID 去重，共 {stats['observed_skill_ids']} 个不同技能标识，{judged_runtime} 个组合有功能裁决。含筛查。仅计本人成功赋职后同角色探针的 role_data.skills 列表，不能据此推定完整技能数量。"],
        ['分支候选',len(processed),'数字为原拆解，B 补充条件，K 组合对照，F 独立子断言。含重复文案，需核对适用性。'],
        ['技能及适用分支总数','待核','核对注册、同源实现和适用条件后再统计。'],
        ['已确认缺陷',len(defects),'，'.join(f'{p} {n}' for p,n in stats['confirmed_defects'].items())]])
    for field,title in (('sampled_frames','双端缩略采样帧'),('raw_pair_frames','双端连续帧')):
        total = stats[field]
        ratio = f"{stats['reviewed_frames']/total:.2%}" if total else '待核'
        summary.append([title,total,f'对照已看缩略帧占比 {ratio}。仅计 Host 与观察端的配对录制，另存的剧本帧和 Solo 未列入。'])
    for machine in ('Host','Solo','Survey'):
        rows = surveys if machine=='Survey' else [r for r in specialty if r['machine']==machine]
        verified = sorted({r['registry'] for r in rows if r['touched']})
        result = dict(runs=len(rows),touched=verified,statuses=dict(Counter(r['status'] for r in rows)),
                      frames=sum(r['frames'] for r in rows),host=sum(r['host'] for r in rows),
                      observer=sum(r['observer'] for r in rows),clean=sum(bool(r['clean']) for r in rows),
                      fixtures=sum(bool(r['fixtures']) for r in rows))
        stats['machines'][machine] = result
        summary.append([machine+' 运行记录',len(rows),
                        f"赋职后有输入的注册 ID {len(verified)} 个，剧本帧 {result['frames']}，"+
                        f"前置写入 {result['fixtures']} 组，清理成功 {result['clean']} 组。原始结果 {result['statuses']}"])
    for key, label in VIEWS.items():
        counts = Counter(r['status'][key] for rows in by_batch.values() for r in rows)
        total = counts['PASS'] + counts['FAIL']
        rate = f'{counts["PASS"]/total:.2%}' if total else '无可计算分母'
        stats['views'][key] = {s:counts[s] for s in STATES}
        summary.append([label+'已判通过或失败',total,'，'.join(f'{s} {counts[s]}' for s in STATES)+'。通过率 '+rate])
    modifiers=table('修饰符实测','编号 名称 清单ID 注册ID 操作与步骤 对照结论及限制 源码 补充定位 归档',[12,20,36,36,54,86,76,70,70])
    for mid,spec in optional('modifier-runs.json',{}).items():
        trace='、'.join(r['case']+' '+r['step']+' '+r['operation'] for r in spec['probes'])
        modifiers.append([mid,spec['name'],spec['catalog_id'],spec['id'] or '无独立注册',trace,spec['note'],spec['source'],
                          '、'.join(spec.get('references',[])),'、'.join(dict.fromkeys('evidence.zip 内 '+r['evidence'] for r in spec['probes']))])
    for tab in ('修饰符','联动专项','外观联动','剧本索引'):
        tabs[tab+'基线'] = ([max(18,min(70,max(len(v.encode('gb18030')) for v in col))) for col in zip(*data[tab])],data[tab])
    summary.extend([['实测功能所涉注册ID',len(stats['decided_registry_ids']),'按已有功能裁决的角色条目对应的注册 ID 去重，包括已验证伪装分支。'],
                    ['联合视角观察',stats['f5_both_decided'],'在同一个子断言上 F5 正背均有 PASS 或 FAIL。'],
                    ['修饰符命令前置',sum(bool(s['probes']) for s in optional('modifier-runs.json',{}).values()),'通过 changeModifier 加入及移除。未判随机获得，也不能由此判定联动成功。'],
                    ['完整验收角色',0,'所有角色均有未核定项。已判定比例仅适用于当前子断言。']])
    rows=[row for batch in by_batch.values() for row in batch]
    decision_sets={k:{(r['id'],r['records'][k].get('skill')) for r in rows if r['status'][k] in ('PASS','FAIL')} & declared for k in VIEWS}
    stats['named_view_counts']={k:len(v) for k,v in decision_sets.items()}
    stats['named_f5']=len(decision_sets['front'] & decision_sets['rear'])
    stats['role_only_function']=dict(Counter(r['status']['function'] for r in rows if r['id'].startswith('R')))
    stats['raw_runner_frames']=sum(r['frames'] for r in live)
    stats['reviewed_share']=(stats['reviewed_frames']+stats['survey_reviewed_frames'])/(stats['raw_pair_frames']+stats['raw_runner_frames'])
    summary.extend([
        ['角色条目功能裁决',stats['role_only_function']['PASS']+stats['role_only_function']['FAIL'],str(stats['role_only_function'])+'。不含修饰符命令或跨角色组合。'],
        ['具名声明正背均有裁决',stats['named_f5'],'按档案编号与技能 ID 对应。一个视角有一项判定即可，不代表全技能通过。'],
        ['具名声明有真实观察视角裁决',stats['named_view_counts']['observer'],'限具名声明，详见具名技能声明表。'],
        ['已看原帧对应文件数',stats['reviewed_frames']+stats['survey_reviewed_frames'],f"总计 {stats['raw_pair_frames']+stats['raw_runner_frames']} 个媒体文件，已看比例 {stats['reviewed_share']:.2%}。包括看过缩略图的原帧，未看整段不算全验。"]])
    write_book(tabs)
    links = 0
    for rid in source:
        for link in re.findall(r'\]\(([^)]+)\)', (ROLES / f'{rid}.md').read_text(encoding='utf-8')):
            location = (ROLES / link.partition('#')[0]).resolve()
            if not location.is_relative_to(ROOT) or not location.is_file():
                raise ValueError(f'Broken link {rid} {link}')
            links += 1
    stats['role_links_checked'] = links
    stats['source_files_linked'] = source_length.cache_info().currsize
    stats['workbook_sheets'] = len(tabs)
    stats['workbook_sha256'] = sha256((HERE/'audit.xlsx').read_bytes()).hexdigest()
    if (HERE/'evidence.zip').is_file():
        stats['archive_sha256'] = sha256((HERE/'evidence.zip').read_bytes()).hexdigest()
    save(HERE / 'metrics.json',json.dumps(stats,ensure_ascii=False,indent=2)+'\n')
    print(len(source),'roles,',len(processed),'candidate checks,',len(tabs),'sheets,',len(live),'live rows')


if __name__ == '__main__':
    main()
