"""Reconcile SRE registration fields, named hooks and Chinese QA catalog rows.
Run from workspace root using Python 3.10+ and ast-grep 0.51+.
"""
from collections import defaultdict, Counter
from pathlib import Path
from xml.etree import ElementTree
import hashlib
import json
import re
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
QA = Path('docs/role-qa')
BASE = Path('mods/star-rail-express/src/main/java')


def save(name, data):
    path = HERE / name
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    temp.replace(path)


def table(z, number):
    strings = [''.join(s.itertext()) for s in ElementTree.fromstring(z.read('xl/sharedStrings.xml'))]
    for r in ElementTree.fromstring(z.read(f'xl/worksheets/sheet{number}.xml')).findall('.//{*}row')[1:]:
        yield [strings[int(c.findtext('{*}v'))] if c.get('t') == 's' else c.findtext('{*}v') for c in r]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def outlines():
    command = ['ast-grep', 'outline', BASE, '--items', 'structure', '--view', 'expanded', '--json=stream']
    data = subprocess.check_output(command, encoding='utf-8')
    return {Path(x['path']): x['items'] for x in map(json.loads, data.splitlines()) if x['language'] == 'Java'}


def members(items):
    for item in items:
        for m in item.get('members', []):
            r = m['range']
            yield m['symbolType'], m['name'], r['start']['line']+1, r['end']['line']+1


def declarations(asts):
    declared = {}
    for file in sorted(asts):
        if not (file.stem.endswith('Roles') or file.stem == 'TraitorAndModifiers'):
            continue
        contents = file.read_text(encoding='utf-8')
        lines = contents.splitlines()
        namespace = re.search(r'String (?:MOD_ID|NAMESPACE) = "(\w+)"', contents)
        ids = {k: v for k, v in re.findall(r'(\w+_ID)\s*=\s*(?:[.\w]+\()?"(\w+)"', contents)}
        for t, symbol, start, end in members(asts[file]):
            if t != 'field':
                continue
            field = ' '.join(lines[start-1:end])
            if 'registerRole(' not in field:
                continue
            if 'new MonokumaRole()' in field:
                constructor = BASE / 'org/agmas/noellesroles/game/roles/neutral/monokuma/MonokumaRole.java'
                assert 'super(ModRoles.MONOKUMA_ID,' in constructor.read_text(encoding='utf-8')
                field = field.replace('new MonokumaRole()', 'new MonokumaRole(MONOKUMA_ID,)')
            match = re.search(r'registerRole\(\s*new\s+([.\w]+)\(\s*([^,]+),', field)
            if not match:
                raise ValueError((file, start, symbol, field))
            clazz, expr = match.groups()
            ns = namespace[1] if namespace else 'noellesroles'
            for key, val in [('SRE.wifiId', 'wifi'), ('SRE.xiaoheihandId', 'xiao_hei_hand'),
                             ('SRE.id', 'starrailexpress'), ('StupidExpress.id', 'stupid_express')]:
                if expr.startswith(key):
                    ns = val
            key = expr.split('(')[-1].strip('() "')
            role_id = ns + ':' + ids.get(key, key)
            if role_id in declared or role_id.endswith('_ID'):
                raise ValueError((role_id, file, start, symbol, expr))
            flags = re.findall(r'\.(set\w+)\((true|false|\d+)\)', field)
            declared[role_id] = dict(symbol=file.stem+'.'+symbol, source=f'{file.as_posix()}:{start}',
                                     end=end, constructor=clazz, options=dict(flags))
    return declared


def skill_entries(asts, symbols):
    result = defaultdict(list)
    for call in ['register','registerLegacy']:
        query = ['ast-grep', 'run', '-l', 'java', '-p', f'RoleSkill.{call}($ROLE, $$$REST)', '--json=stream', BASE]
        matches = subprocess.run(query, capture_output=True, encoding='utf-8')
        if matches.returncode not in (0, 1):
            raise RuntimeError(matches.stderr)
        for row in map(json.loads,matches.stdout.splitlines()):
            file = Path(row['file'])
            line = row['range']['start']['line']+1
            subject = row['metaVariables']['single']['ROLE']['text']
            rid = symbols.get(subject.removesuffix('_ID'))
            if not rid:
                print('Resolve role reference',subject,file,line)
                continue
            method = next((m for t,m,s,e in members(asts[file]) if t == 'method' and s <= line <= e), '<clinit>')
            named = list(re.finditer(r'RoleSkill\.skill\(\s*SRE\.id\("(\w+)"',row['text']))
            for use in named or [None]:
                pos = line + row['text'][:use.start()].count('\n') if use else line
                tag = 'starrailexpress:'+use[1] if use else 'RoleSkill.'+call
                result[rid].append(f'静态技能入口 {tag} · {file.stem}.{method} · {file.as_posix()}:{pos}')
    return result


VISUAL = [
    ('缩放属性', r'Attributes\.SCALE\b'),
    ('可见性', r'\b(?:isInvisibleTo|setInvisible|INVISIBILITY|isInvisible)\b'),
    ('皮肤', r'\b(?:getPsychoSkin|getSkinTextureLocation|setSkin|changeSkin)\b'),
    ('描边或发光', r'\b(?:setGlowingTag|GLOWING|isCurrentlyGlowing|setGlowing|renderOutline|isGlowing)\b'),
    ('粒子', r'\.(?:addParticle|sendParticles|addAlwaysVisibleParticle)\('),
    ('实体生成', r'\.addFreshEntity\('),
    ('手部动作', r'\.swing\('),
    ('视点', r'\.(?:setCameraEntity|setCamera|setCameraType)\('),
    ('声音', r'\.(?:playSound|playNotifySound|playLocalSound)\('),
    ('文字', r'\.(?:displayClientMessage|sendSystemMessage|sendMessage)\('),
]


def candidate_entries(asts, evidence, symbols):
    files = defaultdict(set)
    owners = defaultdict(set)
    for rid, row in evidence.items():
        if 'registration' not in row:
            continue
        key = row['candidate_id'].split(':')[-1]
        constructor = row['registration']['constructor'].split('.')[-1]
        if constructor not in {'NormalRole','SRERole','EggRole','OriginalRole','TouhouRole'}:
            owners[constructor].add(rid)
        for name in {key, row['registration']['symbol'].split('.')[1].lower()}:
            prefix = ''.join(part.capitalize() for part in name.split('_'))
            for suffix in ('PlayerComponent','Component','Role','Handler','Hud','PlayerHandler','Manager','Renderer','Screen'):
                owners[prefix+suffix].add(rid)
            files[name].add(rid)
    pattern = re.compile(r'\b('+'|'.join(map(re.escape,sorted(symbols)))+r')(?:_ID)?\b')
    methods = re.compile(r'^(?:use|handle|onUse|try|start|stop|activate|tick|serverTick|clientTick|onSkill|registerEvents|reset|restore|getShopEntries|render|getDefaultItems|draw|cast|toggle|onDeath|canSee|canUse|canPerceive)')
    classes = [(desc,re.compile(regex)) for desc,regex in VISUAL]
    candidates = defaultdict(dict)
    for file in sorted(asts):
        directory = file.parent.name
        role_owners = owners[file.stem] | (files[directory] if '/role/' in file.as_posix() or '/roles/' in file.as_posix() else set())
        if len(role_owners) > 1:
            role_owners = set()
        lines = file.read_text(encoding='utf-8').splitlines()
        for kind, name, s, e in members(asts[file]):
            if kind != 'method':
                continue
            loc = f'{file.stem}.{name} · {file.as_posix()}'
            def add(rid, tag, number, priority):
                k = (tag,file,name)
                candidates[rid].setdefault(k,(priority, f'自动候选 {tag} · {loc}:{number}'))
            block = lines[s-1:e]
            if role_owners:
                rid = next(iter(role_owners))
                if methods.search(name):
                    tag = '商店' if name == 'getShopEntries' else 'HUD' if 'Hud' in file.stem else '角色逻辑'
                    add(rid, tag, s, 1 if tag != '角色逻辑' or name.startswith(('use','try','handle','onSkill')) else 3)
                for tag, regex in classes:
                    n = next((i for i,line in enumerate(block,s) if regex.search(line)),None)
                    if n:
                        add(rid, tag, n, 2 if tag in ('文字','声音') else 0)
            else:
                for n, line in enumerate(block,s):
                    if 'Roles.' not in line and 'TraitorAndModifiers.' not in line:
                        continue
                    for match in pattern.findall(line):
                        rid = symbols[match]
                        if 'Instinct' in file.stem:
                            add(rid,'直觉可见性引用',n,2)
                        elif 'Hud' in file.stem or '/hud/' in file.as_posix():
                            add(rid,'HUD 引用',n,2)
                        elif 'Render' in file.stem or '/mixin/client/' in file.as_posix():
                            add(rid,'渲染或客户端 Mixin 引用',n,1)
                        elif 'Shop' in file.stem or 'Shop' in name:
                            add(rid,'商店引用',n,2)
                        elif file.stem == 'RoleInitialItems':
                            add(rid,'初始物品引用',n,3)
                        elif 'Component' in file.stem or file.stem.endswith('Item'):
                            add(rid,'能力或交互引用',n,3)
                        elif 'Handler' in file.stem or 'Event' in file.stem or 'Receiver' in file.stem:
                            add(rid,'事件引用',n,4)
    return {rid:[text for _,text in sorted(v.values())] for rid,v in candidates.items()}


def reviewed(asts):
    by_name = defaultdict(list)
    for f in asts:
        by_name[f.stem].append(f)
    notes = defaultdict(list)
    paths = {}
    for row in (HERE / 'review.tsv').read_text(encoding='utf-8').splitlines():
        rid, clazz, method, n, desc = row.split('\t')
        file, = by_name[clazz]
        digest = sha(file)
        paths[file.as_posix()] = digest
        if method != '<field>' and not any(m == method and s <= int(n) <= e for _,m,s,e in members(asts[file])):
            raise ValueError((clazz,method,n))
        name = clazz if method == '<field>' else clazz+'.'+method
        notes[rid].append(f'源码复核（未实测）{desc} · {name} · {file.as_posix()}:{n}')
    lock = HERE / 'review-sha256.json'
    if lock.exists():
        for name, expected in json.loads(lock.read_text(encoding='utf-8')).items():
            if paths.get(name) != expected:
                raise ValueError(f'需复核变动源码 {name}')
    save('review-sha256.json', dict(sorted(paths.items())))
    return notes


def main():
    asts = outlines()
    declared = declarations(asts)
    with zipfile.ZipFile(QA/'role-description-tests.xlsx') as z:
        batches = defaultdict(list)
        for row in table(z,4):
            if row[2].startswith('star-rail-express-'):
                batches[row[2]].append(row)
        sources = {r[0]: r for r in table(z,9)}
        descriptions = defaultdict(list)
        for line in table(z,5):
            descriptions[line[0].split('-')[0]].append(line[:5])
        notes = defaultdict(list)
        for line in table(z,10):
            notes[line[0]].append(line[3:6])
    checklist = (QA/'role-description-tests.md').read_text(encoding='utf-8').splitlines()
    result = {}
    evidence = {}
    used = set()
    counts = Counter()
    for name, rows in sorted(batches.items()):
        assert 0 < len(rows) <= 10
        for r in rows:
            rid, label, batch, catalog_id, kind, setup, observe = r[:7]
            assert sum(f'| {rid} |' in line and catalog_id in line and setup in line and observe in line for line in checklist) == 1, rid
            source = sources[rid]
            role_id = source[3]
            path, number = source[7].split('#L')
            resource = Path(path)
            if sha(resource) != source[9] or source[8] not in resource.read_text(encoding='utf-8').splitlines()[int(number)-1]:
                raise ValueError((rid, source[7], 'resource drift'))
            for key, text, loc in notes[rid]:
                path, n = loc.split('#L')
                if key not in Path(path).read_text(encoding='utf-8').splitlines()[int(n)-1]:
                    raise ValueError((rid, key, loc, 'translation drift'))
            summary = result[rid] = []
            evidence[rid] = dict(batch=batch, label=label, catalog_id=catalog_id, candidate_id=role_id,
                                 resource=source[7], key=source[8], claims=len(descriptions[rid]), additional=len(notes[rid]))
            counts.update({'claims':len(descriptions[rid]), 'additional':len(notes[rid])})
            if role_id not in declared:
                summary.append(f'待核实 {role_id} 未命中主模组静态注册字段。需核实实际模式、跨模组别名与运行时注册。文案见 {source[7]}')
                continue
            used.add(role_id)
            meta = declared[role_id]
            evidence[rid]['registration'] = meta
            summary.append(f"静态注册字段 {role_id} · {meta['symbol']} · {meta['constructor']} · {meta['source']}")
    print(len(batches), len(result), counts, len(declared), len(used))
    print('Only checklist', [(k, row['candidate_id']) for k,row in evidence.items() if 'registration' not in row])
    print('Only code', sorted(set(declared)-used))
    symbols = {row['registration']['symbol']:rid for rid,row in evidence.items() if 'registration' in row}
    skills = skill_entries(asts, symbols)
    notes = reviewed(asts)
    candidates = candidate_entries(asts, evidence, symbols)
    print('Skill entries',len(skills),sum(map(len,skills.values())),'Candidates',len(candidates))
    for rid, row in evidence.items():
        row['skill_entries'] = skills.get(rid,[])
        row['candidates'] = candidates.get(rid,[])
        row['source_review'] = notes.get(rid,[])
        result[rid].extend(row['source_review'])
        result[rid].extend(row['skill_entries'])
        result[rid].extend(row['candidates'][:9])
    save('registry.json', {'roles':evidence, 'unmatched_source':{k:v for k,v in declared.items() if k not in used}})
    save('index.json',result)


if __name__ == '__main__':
    main()
