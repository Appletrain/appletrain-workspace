"""Run from the workspace root. Read the baseline scripts without writing their outputs."""
from collections import defaultdict, Counter
from functools import cache
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
QA = HERE.parents[1]
PRE = QA / "audit-20261216"
MANIFEST = json.loads(Path("workspace.manifest.json").read_text("utf8"))["mods"]
MODS = {m["id"]: m["mod_id"] for m in MANIFEST}
PATHS = [d for m in MANIFEST for k in ("main", "client")
         if (d := Path(m["dir"], "src", k, "java")).is_dir()]


def load_module(script):
    spec = spec_from_file_location(script.stem, script)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sre = load_module(PRE / "sre/audit.py")
addons = load_module(PRE / "addons/build_index.py")


def save(filename, data):
    p = HERE / filename
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", "utf8")
    tmp.replace(p)


@cache
def lines(path):
    return Path(path).read_text("utf-8-sig").splitlines()


@cache
def resource(path):
    return json.loads(Path(path).read_text("utf-8-sig"))


def norm(value):
    return re.sub(r"§.|\s", "", (value or "").replace("%%","%"))


def read_catalog():
    catalog = {}
    with zipfile.ZipFile(QA/"role-description-tests.xlsx") as z:
        batches = defaultdict(list)
        for r in sre.table(z, 4):
            batches[r[2]].append(r)
        src = {r[0]: r for r in sre.table(z, 9)}
        extra = list(sre.table(z, 10))
        claims = Counter(row[0].split('-')[0] for row in sre.table(z, 5))
        modifiers = list(sre.table(z, 7))
    assert len(batches) == 35
    md = (QA/"role-description-tests.md").read_text("utf8")
    for batch, rows in batches.items():
        section = md.split("### "+batch+"\n", 1)[1].split("### ", 1)[0]
        assert 1 <= len(rows) <= 10
        mod = batch.rsplit("-", 1)[0]
        for rid, name, _, code, kind, action, expected, *_ in rows:
            assert any(all(t in line for t in [rid, name, code, action, expected]) for line in section.splitlines())
            row = src[rid]
            assert row[2] == code and rid not in catalog
            path, n = row[7].rsplit("#L", 1)
            assert sre.sha(Path(path)) == row[9] and row[8] in lines(path)[int(n)-1]
            desc = resource(path)[row[8]]
            catalog[rid] = dict(mod=mod, mod_id=MODS[mod], role=row[3], batch=batch, name=name, code=code,
                                kind=kind, claims=claims[rid], source=row[7], key=row[8],
                                description_length=len(desc), extra=0)
    drift = []
    for rid, _, _, key, desc, loc, *_ in extra:
        p, n = loc.rsplit("#L", 1)
        assert key in lines(p)[int(n)-1]
        if norm(resource(p)[key]) != norm(desc):
            drift.append([rid,key,loc])
        catalog[rid]["extra"] += 1
    for row in modifiers:
        for i,suffix in [(5,""),(6,".simple")]:
            key = "info.screen.modifier."+row[3]+suffix
            assert any(norm(resource(p).get(key)) == norm(row[i]) for p in row[-1].splitlines()), (row[0], key)
    assets = {p.as_posix(): sre.sha(p) for m in MANIFEST for folder in ("main", "client")
              for p in sorted(Path(m["dir"], "src", folder, "resources").glob("**/assets/*/lang/zh_cn.json"))}
    save("zh-sha256.json", assets)
    save("catalog.json", catalog)
    save("checklist.json", dict(batches={k:[v[0] for v in vs] for k,vs in batches.items()},
                                roles=len(catalog), descriptions=sum(claims.values()), extra=len(extra),
                                extra_nonliteral=drift, modifiers=len(modifiers), resources=len(assets)))
    return catalog


def structure():
    args = ["ast-grep", "outline", *PATHS, "--items", "structure", "--view", "expanded", "--json=stream"]
    data = subprocess.check_output(args, encoding="utf8")
    return {Path(d["path"]):d["items"] for d in map(json.loads, data.splitlines()) if d["language"] == "Java"}


def baseline(catalog, asts):
    # Rebuild both previous indices from the current files in memory.
    result = {}
    sre.save = lambda key, data: result.update(data) if key == "index.json" else None
    sre.outlines = lambda: {p:v for p,v in asts.items() if p.is_relative_to(sre.BASE)}
    sre.main()
    for rid, row in catalog.items():
        i = int(rid[1:])
        if i < 184:
            continue
        mod = row["mod"]
        classes = {item["name"]:(p.as_posix(), item.get("members", []))
                   for p, items in asts.items() if p.parts[1] == mod
                   for item in items if item["name"] == p.stem}
        cls, n = addons.ENTRIES[i]
        text = lines(classes[cls][0])[n-1]
        assert re.search(r"registerRole\(|registrar\.(add|modify|replace)\(|addFalcon\(", text), (rid,text)
        action = "注册入口"
        if 217 <= i <= 233:
            action = "修改已有注册"
        if i in (220,221):
            action = "替换 "+("bouns:creeper" if i==220 else "noellesroles:delayer")+" →"
        def pointer(location):
            path, member = location.rsplit(" ", 1)
            return f" · {member} · {path}"
        refs = ["源码定位 "+action+" "+row["role"]+pointer(addons.position(classes,cls,n))]
        for name, number, note in addons.NOTES.get(i, []):
            refs.append("前次静态批注（本次校验成员位置）"+note+pointer(addons.position(classes,name,number)))
        for item in addons.find_candidates(classes,row["code"].split(":")[1],i):
            label, location = item.split(" ",1)
            refs.append(label+pointer(location))
        result[rid] = refs
    assert set(result) == set(catalog)
    return result


def query(pattern):
    args = ["ast-grep","run","-l","java","-p",pattern,"--json=stream",*PATHS]
    data = subprocess.run(args,capture_output=True,encoding="utf8")
    if data.returncode not in (0,1):
        raise ValueError(data.stderr)
    for row in map(json.loads,data.stdout.splitlines()):
        path = Path(row["file"])
        yield path,row["range"]["start"]["line"]+1,row


# Checked against the owner / role extension declarations. Refuse unrecognized paths.
ADDON_OWNERS = {
    "CoreRoleExtensionProvider":{97:187,121:199,126:199,154:190,174:189,196:185,230:186,397:192,426:194,450:196},
    "AntManRole":201,"SilencerEventHandler":207,"TaotieHandler":209,"VampireEventHandler":{37:210,66:211},
    "WardenSkills":216,"VanillaModifyDefinitions":{194:223,249:217,486:226,514:232,536:219},
    "ReplacementDefinitions":{89:220,131:221},"BetterGangsterRole":234,"GreenRole":235,
    "ReimuEvents":241,"ShionEvents":242,"AndersonEmployeeGroupOverloadHandler":243,
    "AndersonEmployeeSummonHandler":{75:243,82:244},"ArFalconAssaultSkillHandler":245,
    "ArFalconBlitzSkillHandler":246,"ArFalconDeadshotSkillHandler":247,"ArFalconReconSkillHandler":248,
    "ArFalconThunderSkillHandler":249,"OlderTrapperSkillHandler":253,"SuikaRoleProvider":254,
    "BetterDreamProvider":255,"NunProvider":263,"SilentHunterProvider":266,"AddonSkills":267,
    "GaoxiaodiRoles":268,"WanyeBloodMechanic":269,"HuangThrallSkills":270,"JiuhuSkills":271,
    "TaiyuanSkills":272,"YaqiSkills":273,"ModRoles":{62:276,227:240,260:240},
}


def definition_id(path, expr, classes):
    owner = path
    if "(" not in expr:
        if "." in expr:
            cls,expr = expr.split(".")
            owner, = classes[path.parts[1],cls]
        decl = re.search(r"\b"+re.escape(expr)+r"\s*=\s*([^;]+);","\n".join(lines(owner)))
        expr = decl[1].strip()
    tokens = re.findall(r'"([a-z0-9_./]+)"',expr)
    if len(tokens)==2:
        return ":".join(tokens)
    assert len(tokens)==1, expr
    namespace = {"StupidExpress":"stupid_express","Noellesroles":"noellesroles"}.get(
        expr.split(".")[0], MODS[path.parts[1]])
    return namespace+":"+tokens[0]


def locate(asts,path,num):
    name = next((m for t,m,s,e in sre.members(asts[path]) if t=="method" and s<=num<=e),"<clinit>")
    return f"{path.stem}.{name} · {path.as_posix()}:{num}"


def callbacks(asts,classes,p,handler):
    """Resolve method references and simple component receivers inside one AST lambda."""
    calls = []
    def add(owner, member):
        if (owner,member) not in calls:
            calls.append((owner,member))
    expr = " ".join(handler.split())
    ref = re.fullmatch(r"(?:\w+\.)*(\w+)::(\w+)",expr)
    if ref:
        add(*ref.groups())
    for owner,m in re.findall(r"\b([A-Z]\w*)\.(\w+)\(",expr):
        if owner.endswith(("Handler","Handlers","Role","Service","Events","Mechanics","Manager")) or (
                owner in {"TimeStopEffect","BowenBadgeItem","JiuhuGomoku","TulpaEvents"}):
            add(owner,m)
    plain = re.match(r"\w+ -> (\w+)\(",expr)
    if plain:
        add(p.stem,plain[1])
    pattern = (r"\b(?:(\w+) = (?:\w+\.)*?)?([A-Z]\w*)\.(\w+)"
               r"\.get\((?:\w+|\w+\.player\(\))\)(?:\.(\w+)\()?")
    for var,owner,key,method in re.findall(pattern,expr):
        if owner in {"ModComponents","PortComponents"}:
            keyclasses = classes[p.parts[1],owner]
            if len(keyclasses)!=1:
                continue
            typ = re.search(r"(?:SparseRoleSlotKey|ComponentKey)<(\w+)> "+re.escape(key)+r"\b",
                            "\n".join(lines(keyclasses[0])))
            if not typ:
                continue
            owner = typ[1]
        elif key!="KEY" or not owner.endswith("PlayerComponent") or owner.startswith("SRE"):
            continue
        if method:
            add(owner,method)
        if var:
            for m in re.findall(r"\b"+re.escape(var)+r"\.(\w+)\(",expr):
                add(owner,m)
    direct = []
    for cls,m in calls:
        files = classes[p.parts[1],cls]
        if len(files)!=1:
            continue
        file, = files
        direct.extend(locate(asts,file,s) for t,name,s,e in sre.members(asts[file])
                      if t=="method" and name==m)
    return direct


def skills(catalog, asts, index):
    classes = defaultdict(list)
    for path in asts:
        classes[path.parts[1],path.stem].append(path)
    syms = {v["symbol"]:k for k,v in sre.declarations(sre.outlines()).items()}
    sre_rid = {v["role"]:r for r,v in catalog.items() if v["mod"]=="star-rail-express"}
    bindings = defaultdict(list)
    for cls in ("RoleSkill","RolePassive"):
        for path,n,row in query(cls+".register($R, $$$ARGS)"):
            if path.parts[1] == "star-rail-express":
                obj = row["metaVariables"]["single"]["R"]["text"].removesuffix("_ID")
                bindings[path].append((n,row["range"]["end"]["line"]+1,sre_rid[syms[obj]]))
    results = []
    for kind,pattern in (("RoleSkill","RoleSkill.skill"), ("RolePassive","RolePassive.passive"),
                         ("RoleSkill","io.wifi.starrailexpress.api.RoleSkill.skill")):
        signature = "($ID, $NAME, $DELAY, $HANDLER)" if kind == "RolePassive" else "($ID, $NAME, $HANDLER)"
        for p,n,row in query(pattern+signature):
            var = row["metaVariables"]["single"]
            mod = p.parts[1]
            skill = definition_id(p,var["ID"]["text"],classes)
            if mod == "star-rail-express":
                rid, = [r for a,b,r in bindings[p] if a<=n<=b]
            else:
                owner = ADDON_OWNERS[p.stem]
                i = owner[n] if isinstance(owner,dict) else owner
                rid = f"R{i:03d}"
            assert catalog[rid]["mod"] == mod
            # Capture only the build chain after this call. Avoid options inside the lambda.
            end = row["range"]["end"]
            src = lines(p)
            tail = src[end["line"]][end["column"]:]+"\n"+"\n".join(src[end["line"]+1:end["line"]+30])
            chain = tail.split(".build()",1)[0] if ".build()" in tail else ""
            flags = dict(re.findall(r"\.(shifted|modeSwitch|showOnHud|announceToSelf|cooldownSeconds|cooldownTicks|withTarget|holdIntervalTicks|toggleable)\(((?:[^()\n]|\(\))+)\)",chain))
            if kind=="RolePassive":
                flags = {"interval":var["DELAY"]["text"]}
            handler = var["HANDLER"]["text"]
            direct = callbacks(asts,classes,p,handler)
            body = var["HANDLER"]["range"]
            span = [body[k]["line"]+1 for k in ("start","end")]
            assert 1 <= n <= span[0] <= span[1] <= len(src)
            record = dict(rid=rid, mod=mod, role=catalog[rid]["role"], skill=skill, kind=kind,
                          source=locate(asts,p,n), key=var["NAME"]["text"].strip('"'),
                          options=flags, handler=direct, callback_lines=span)
            results.append(record)
    results.sort(key=lambda x:(x["rid"],x["source"],x["skill"]))
    assert len(results)==len(set((r["rid"],r["skill"]) for r in results))
    for rid,entries in index.items():
        entries[:] = [t for t in entries if not t.startswith("静态技能入口") or "RoleSkill.registerLegacy" in t]
        for rec in reversed([r for r in results if r["rid"]==rid]):
            for method in rec["handler"]:
                entries.insert(1,"处理器调用候选 "+rec["skill"]+" · "+method)
            start,end = rec["callback_lines"]
            entries.insert(1,f'{rec["kind"]} 声明 {rec["skill"]}（回调 L{start}–{end}） · {rec["source"]}')
    for path,n,row in query("GKeyRoleSkill.register($R, $$$ARGS)"):
        target = row["metaVariables"]["single"]["R"]["text"]
        rid = {"BetterGangsterRole.role()":"R234","OtakuRole.role()":"R236",
               "ModRoles.JOSUKE":"R238","ModRoles.KIRA":"R239"}[target]
        index[rid].insert(1,"客户端 G 键入口 · "+locate(asts,path,n))
    save("skills.json",results)
    print("named declarations",Counter(r["kind"] for r in results),len(set(r["rid"] for r in results)))


def verify_links(index):
    refs = {(p,int(i)) for entries in index.values() for text in entries
            for p,i in re.findall(r"(mods/[^\s]+?\.java):(\d+)",text)}
    for path,number in refs:
        assert 1<=number<=len(lines(path)), (path,number)
    print("unique Java locations",len(refs))


def verified_notes(asts,index):
    classes = defaultdict(list)
    for p in asts:
        classes[p.stem].append(p)
    notes = defaultdict(list)
    hashes = {}
    for line in (HERE/"review.tsv").read_text("utf8").splitlines():
        ids,cls,num,token,kind,text = line.split("\t")
        num = int(num)
        path, = [p for p in classes[cls] if token in "".join(lines(p)[num-1:num])]
        hashes[path.as_posix()] = sre.sha(path)
        members = [m for t,m,s,e in sre.members(asts[path]) if s<=num<=e]
        if cls=="VengeanceAgent" and num==93:
            member = "<init>"
        elif cls in ("ServerSmokeAreaManager","ClientSmokeAreaManager") and num>32:
            member = "SmokeArea."+("applyBlindnessToPlayers" if cls.startswith("Server") else "spawnSmokeParticles")
        elif members:
            member = members[0]
        else:
            assert cls == "ModRolesInitialEventRegister" and num >= 332
            member = "<clinit>"
        ptr = f"{cls}.{member} · {path.as_posix()}:{num}"
        for rid in ids.split(","):
            notes[rid].append(f"源码复核（{kind}）{text} · {ptr}")
    lock = HERE/"review-sha256.json"
    if lock.exists():
        previous = json.loads(lock.read_text("utf8"))
        changed = [name for name,digest in previous.items() if hashes.get(name)!=digest]
        if changed:
            raise ValueError(f"Review the static notes for changed files {changed} before refreshing hashes.")
    save(lock.name,dict(sorted(hashes.items())))
    save("review.json",dict(sorted(notes.items())))
    for rid,refs in notes.items():
        if rid in index:
            index[rid][1:1] = refs


def reconcile(catalog,index):
    health = HERE.parent/"health.json"
    if not health.exists():
        return
    runtime = json.loads(health.read_text("utf8"))
    roles = set(runtime["roles"])
    claims = defaultdict(list)
    for rid,row in catalog.items():
        claims[row["role"]].append(rid)
    absent = sorted(set(claims)-roles)
    directories = [str(d) for d in PATHS]
    misses = {}
    for role in absent:
        # No inference from a translation key or a partial match in a longer ID.
        name = role.split(":")[-1]
        pattern = r'"(?:[a-z0-9_]+:)?'+re.escape(name)+r'"'
        q = subprocess.run(["rg","-n","-i","-g","*.java",pattern,*directories],
                           capture_output=True,encoding="utf8")
        assert q.returncode in (0,1), q.stderr
        matches = [line.split(":",2)[:2] for line in q.stdout.splitlines()]
        misses[role] = dict(rids=claims[role], quoted_literals=matches)
        for rid in claims[role]:
            index[rid][0] = (f"未命中 {role}。本次 bridge.health 不含该候选；"
                             f"工作区 Java 精确 ID 字符串命中 {len(matches)} 行。档案 {catalog[rid]['source']}")
    save("reconciliation.json",dict(health_sha256=sre.sha(health),loaded=len(set(MODS.values())&set(runtime["mods"])),
           registered=len(roles), registered_without_checklist=sorted(roles-set(claims)),
           shared={k:v for k,v in claims.items() if len(v)>1}, missing=misses))


def main():
    catalog = read_catalog()
    asts = structure()
    index = baseline(catalog,asts)
    skills(catalog,asts,index)
    verified_notes(asts,index)
    reconcile(catalog,index)
    verify_links(index)
    save("index.json",index)


if __name__ == "__main__":
    main()
