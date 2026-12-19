"""Build the R184-R276 local QA evidence map. Run with Python 3 from workspace root."""
import collections
import hashlib
import json
import re
import subprocess
import xml.etree.ElementTree as et
import zipfile
from pathlib import Path

OUT = Path(__file__).resolve().parent
QA = OUT.parents[1]
WORK = QA.parents[1]


def sheets():
    with zipfile.ZipFile(QA / 'role-description-tests.xlsx') as z:
        words = [''.join(n.itertext()) for n in et.fromstring(z.read('xl/sharedStrings.xml'))]
        for n in (4, 5, 9, 10):
            xml = et.fromstring(z.read('xl/worksheets/sheet%d.xml' % n))
            rows = []
            for row in xml.findall('.//{*}row')[1:]:
                cols = [''] * 18
                for cell in row:
                    i = ord(cell.get('r')[0]) - ord('A')
                    v = cell.findtext('{*}v') or ''
                    cols[i] = words[int(v)] if cell.get('t') == 's' else v
                if cols[0][:4] >= 'R184':
                    rows.append(cols)
            yield rows


def outline(mod):
    paths = [p for p in [Path('mods', mod, 'src', k, 'java') for k in ('main', 'client')] if (WORK / p).is_dir()]
    proc = subprocess.run(['ast-grep', 'outline', *paths, '--items', 'structure', '--view', 'expanded', '--json=stream'],
                          check=True, cwd=WORK, capture_output=True, encoding='utf-8')
    classes = {}
    for line in proc.stdout.splitlines():
        unit = json.loads(line)
        path = Path(unit['path']).as_posix()
        for item in unit['items']:
            if item['name'] == Path(path).stem:
                classes[item['name']] = (path, item.get('members', []))
    return classes


# (class, source line) for the 2026-12-16 checkout. Stop on declaration drift.
ENTRIES = {}


def assign(first, classes, lines):
    if isinstance(classes, str):
        classes = [classes] * len(lines)
    assert len(classes) == len(lines)
    ENTRIES.update({first + i: (name, n) for i, (name, n) in enumerate(zip(classes, lines))})


assign(184, 'CoreRoleExtensionProvider', [60,191,202,79,183,163,135,309,387,367,414,292,439,334,182,105])
assign(200, [x+'Role' for x in 'Angler AntMan BloodServant CorruptCop Dreamer InstantKiller Kidnapper Silencer ShadowGuard Taotie Vampire Werewolf'.split()], [25,31,23,30,23,35,26,22,22,23,20,22])
assign(212, 'CowboyMod', [72,81,86])
assign(215, ['HuaRoles','WardenRoleExtension'], [12,97])
assign(217, 'VanillaModifyDefinitions', [243,311,530])
assign(220, 'ReplacementDefinitions', [47,51])
assign(222, 'VanillaModifyDefinitions', [146,188,367,261,473,321,108,574,271,387,508,348])
assign(234, ['BetterGangsterRole','GreenRole','OtakuRole'], [110,220,125])
assign(237, 'ModRoles', [88,147,135,159,63,113])
assign(243, 'QihaiRoleExtensionProvider', [64,94,121,127,123,129,125,161,133,189,220])
assign(254, 'SuikaRoleProvider', [41])
assign(255, [x+'Provider' for x in 'BetterDream Cleaner CottonAdmin CottonCarrier Coward IceCreamLi King MushroomGrower Nun Performer RollerSkater SilentHunter'.split()], [123,165,101,134,79,65,151,74,145,82,120,158])
assign(267, [x+'Roles' for x in 'Addon Gaoxiaodi Huang Huang Jiuhu Taiyuan Yaqi Youhun'.split()], [222,111,86,87,83,71,121,57])
assign(275, ['DevilRole','ModRoles'], [48,28])

ALIASES = {186:'Drone', 202:'MoonDuel', 207:'Silencer', 210:'MoonDuel',211:'MoonDuel',213:'Duelist',214:'Duelist',
           218:'RedNavy', 254:'BingSuika', 256:'Cleaner', 267:'Changhong', 270:'Traitor',272:'Taiyuan',273:'Yaqi'}


def position(classes, name, number):
    path, members = classes[name]
    if 'mods/tulpa-addon/' in path and (name,number) in {('DevilRole',48),('ModRoles',28)}:
        assert (WORK / path).read_text('utf8').splitlines()[number-2].strip() == 'static {'
        return f'{path}:{number} {name}.<clinit>'
    for m in members:
        if m['range']['start']['line'] < number <= m['range']['end']['line']+1:
            return f"{path}:{number} {name}.{m['name']}"
    raise ValueError(f'No AST member at {path}:{number}')


def find_candidates(classes, key, i):
    names = [key.replace('_','').lower().removeprefix('sin')]
    if i in ALIASES:
        names.append(ALIASES[i].lower())
    groups = collections.defaultdict(list)
    for cls, (path, members) in sorted(classes.items()):
        if not any(k in cls.lower() for k in names):
            continue
        if i == 269 and 'Thrall' in cls:
            continue
        if i == 276 and 'Devil' in cls:
            continue
        for m in members:
            if m['astKind'] != 'method_declaration':
                continue
            method = m['name']
            if re.match(r'^(get|set|write|read|load|save|init|build|sync|copy|register|lambda|toString|equals|hashCode|deserialize|serialize)', method):
                continue
            if re.search('render|draw|glow|outlin|highlight|visib|skin|scale|model|particle|pose|camera|fog|animat',method,re.I) and not re.search('Cooldown|EmptyVisible',cls+method):
                group = '显示或形态'
            elif re.search('^use|try|[Ss]kill|activat|trigger|^on[A-Z]|apply|serverTick|perform|purchase|execute|win|interact|handle|start|stop|consume|tick|cast|damage|reset|cleanup|cooldown|attack|death|revive|transform|cancel', method):
                group = '机制'
            else:
                continue
            score = 2*bool(re.search('Skill|Mechanic|Service|Event|Handler|Component|Render|Mixin|Layer|Hud', cls))
            score += bool(re.match('render|draw|on[A-Z]|use|activate|try|handle|execute', method))
            score -= bool(re.search('Payload|Packet|Accessor|Config|Resource|ModelData',cls))
            line = m['range']['start']['line']+1
            groups[group].append((-score, cls, line, f'{path}:{line} {cls}.{method}'))
    for group in ('机制','显示或形态'):
        seen = collections.Counter()
        for _, cls, _, pointer in sorted(groups[group]):
            if seen[cls] == 2:
                continue
            seen[cls] += 1
            yield f'自动候选（{group}） {pointer}'
            if sum(seen.values()) >= 4:
                break


def main():
    roles, clauses, resources, extras = sheets()
    src = {row[0]:row for row in resources}
    md = (QA / 'role-description-tests.md').read_text('utf-8')
    batches = collections.defaultdict(list)
    for role in roles:
        batches[role[2]].append(role)
    assert len(batches)==16 and len(roles)==93 and max(map(len,batches.values()))<=10
    memo = {}
    out = {}
    last_mod = None
    for batch, chunk in batches.items():
        mod = batch.rsplit('-',1)[0]
        if mod != last_mod:
            classes = outline(mod)
            last_mod = mod
        section = md.split('### '+batch+'\n',1)[1].split('### ',1)[0]
        for r, title, _, catalog, _, steps, expected, *_ in chunk:
            i = int(r[1:])
            assert any(all(token in ln for token in [r, title, catalog, steps, expected]) for ln in section.splitlines()), r
            _, _, code, target, _, _, _, anchor, key, digest, *_ = src[r]
            assert code == catalog
            loc, line = anchor.rsplit('#L',1)
            raw = (WORK / loc).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == digest and key in raw.decode('utf-8-sig').splitlines()[int(line)-1], r
            json.loads(raw.decode('utf-8-sig'))[key]
            cls, n = ENTRIES[i]
            text = (WORK / classes[cls][0]).read_text('utf8').splitlines()[n-1]
            assert re.search(r'registerRole\(|registrar\.(add|modify|replace)\(|addFalcon\(',text), (r, text)
            what = '注册入口'
            if 217 <= i <= 233:
                what = '修改现有角色 '+target
            if i in [220,221]:
                what = '替换 '+('bouns:creeper' if i==220 else 'noellesroles:delayer')+' → '+target
            if i == 215:
                what = '注册 huarolemods:vengeance_agent，勿与组件 western_cowboy:vengeance_agent 混用'
            refs = [f'源码已核（{what}） '+position(classes,cls,n)]
            for name, number, note in NOTES.get(i,[]):
                refs.append('源码已核（'+note+'） '+position(classes,name,number))
            checked = {entry.rsplit(' ',1)[1] for entry in refs}
            refs.extend(x for x in find_candidates(classes, catalog.split(':')[1], i) if x.rsplit(' ',1)[1] not in checked)
            out[r] = refs
            memo[r] = [batch,target,len([c for c in clauses if c[0].startswith(r+'-')]), len([x for x in extras if x[0]==r])]
        print(batch,len(chunk), 'checked')
    for filename, data in [('index.json',out),('batches.json',memo)]:
        (OUT / filename).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


NOTES = {
    186:[('DronePlayerRendererMixin',27,'给 PlayerRenderer 增加装备层'),('DroneOperatorEquipmentLayer',42,'驾驶时的双手控制器'),('DroneOperatorEquipmentLayer',44,'换电时手持电池'),('DroneOperatorEquipmentLayer',48,'开箱过程的第三人称无人机')],
    191:[('SevenSinV2BehaviorHooks',349,'击杀战利品处理'),('SevenSinV2BehaviorHooks',406,'物品可转移判定')],
    200:[('AnglerFishingMixin',79,'钓获物入包'),('AnglerFishingMixin',107,'按等级随机抽取')],
    201:[('AntManPlayerComponent',140,'扩大和缩小采用 1.35 及 0.55 参数'),('AntManPlayerComponent',174,'SCALE 临时加算修饰'),('AntManPlayerComponent',199,'移除缩放修饰')],
    213:[('WesternCowboyRole',30,'对决者在此入口返回空商品列表'),('CowboyMod',125,'另有自定义条目映射，须实机查最终商店')],
    214:[('WesternCowboyRole',30,'对决者在此入口返回空商品列表'),('CowboyMod',126,'另有自定义条目映射，须实机查最终商店')],
    217:[('VanillaModifyDefinitions',253,'调用开灯逻辑'),('VanillaRoleService',422,'净化扫描存活玩家，距离平方不超过 25')],
    219:[('VanillaRoleService',923,'福利状态切换')],
    223:[('VanillaModifyDefinitions',282,'目标重选余额门槛为 5'),('VanillaModifyDefinitions',301,'成功重选后扣 5 金币')],
    224:[('VanillaModifyDefinitions',377,'一次性商品覆写为 400 金币')],
    225:[('VanillaRoleService',702,'净化分支移除黑暗与失明')],
    227:[('VanillaModifyDefinitions',327,'重算商店价格'),('VanillaRoleService',201,'触发停电商品冷却')],
    229:[('VanillaModifyDefinitions',584,'巡警商店改价为 275 金币')],
    230:[('VanillaModifyDefinitions',273,'修改 R208 的注册目标，按覆写开关分组')],
    233:[('VanillaModifyDefinitions',360,'喷溅药水隐身 900 tick'),('VanillaModifyDefinitions',361,'新增商品价格 250 金币')],
    236:[('OtakuRollAnimationMixin',83,'翻滚矩阵缩放')],
    238:[('JosukeHudRenderer',21,'本人 HUD 入口')],
    239:[('KiraHudRenderer',24,'本人 HUD 入口')],
    240:[('PigPlayerRendererMixin',64,'拦截 PlayerRenderer 并绘制猪形态'),('PigPlayerRendererMixin',133,'绘制猪身'),('PigPlayerRendererMixin',171,'保留玩家头部')],
    241:[('BarrierRenderer',68,'世界空间圆柱形结界')],
    242:[('ShionButterflyHatLayer',72,'绘制动态蝴蝶结附着层')],
    250:[('QihaiRoleExtensionProvider',171,'默认上限与概率均为 0，能否自选取决于 experimental')],
    251:[('QihaiRoleExtensionProvider',143,'默认上限与概率均为 0，能否自选取决于 experimental')],
    254:[('SuikaRoleProvider',53,'变大技能 suika_big'),('SuikaRoleProvider',61,'变小技能 suika_small'),('BingSuikaRole',367,'SCALE 临时放大'),('BingSuikaRole',378,'SCALE 临时缩小')],
    264:[('PerformerPuppetRenderer',86,'傀儡实体有盔甲、手持物、披风及头部层'),('PerformerPuppetRenderer',115,'委托父类渲染傀儡'),('PerformerPuppetRenderer',265,'视觉比例缩放')],
    267:[('AddonRoles',602,'高亮光环按距离平方判断')],
    268:[('GaoxiaodiRoles',89,'虚境技能定义')],
    269:[('WanyeBloodMechanic',225,'已用次数达到上限后拒绝，常量为 2'),('WanyeBloodMechanic',387,'回放身份写入倒戈者')],
    270:[('WanyeBloodMechanic',387,'复活后回放身份与生前职业分开核查')],
    271:[('JiuhuFoxRenderMixin',36,'狐狸渲染成功才取消玩家原渲染'),('JiuhuHeldItemLayer',63,'GeckoLib 按骨骼区分主副手'),('JiuhuFoxRenderer',96,'绘制前判断头部隐藏'),('JiuhuFoxRenderer',106,'绘制后恢复头部'),('JiuhuFoxRenderer',169,'逐骨骼分派附着层')],
    273:[('AnimalDisguiseRenderMixin',59,'动物伪装渲染成功后取消原渲染')],
    274:[('YouhunMechanics',141,'游魂形态初始化'),('YouhunMechanics',284,'附身维持逻辑')],
    275:[('TulpaInstinctHandler',72,'开启本能时签约玩家专色，未签约者返回灰色，须核对注释与画面')],
    276:[('TulpaInstinctHandler',60,'图帕旁观且本能开启时玩家白色高亮'),('TulpaInstinctHandler',88,'图帕存活且绑定目标白色高亮'),('TulpaInstinctHandler',96,'死亡后取消职业名显示')],
    215:[('VengeanceAgent',69,'角色命名空间'),('HuaRoleComponents',15,'组件命名空间')],
    221:[('VanillaModifyDefinitions',448,'替换后另有修改路径，核实运行时选项')],
}

if __name__=='__main__':
    main()
