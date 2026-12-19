"""Build standalone agent-qa scenarios. Run locally, never edit the previous checkpoint."""
import copy, json, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / 'audit-20261216'
with zipfile.ZipFile(OLD / 'evidence.zip') as old:
    TEMPLATE = json.loads(old.read('pair_big/dual_suika/scenario.json'))
BATCHES = {rid: (batch, role, key) for role, (batch, rid, key)
           in json.loads((OLD/'batches.json').read_text()).items()}
written = {}

class Scenario:
    def __init__(self, rid, name, bots=()):
        batch, role, key = BATCHES[rid]
        self.path = HERE / batch / f'live_{rid}_{name}.json'
        self.case = copy.deepcopy(TEMPLATE)
        self.cid = self.path.stem
        self.key = key
        self.n = 0
        self.case.update(role=role, case_id=self.cid, run_id='live', gate='needs_review',
                         bots=[], setup=[], steps=[], assertions=[], cleanup=[], component_samples={})
        self.case['preconditions'].update(registry_candidate=key, dependency_status={},
            installed=[], available=[], status='live_check', sync_action='none')
        self.section = 'setup'
        self.add('bridge.health')
        self.add('world.open', world='AuditWorld')
        self.add('case.reset')
        for actor, pos, _ in bots:
            spec = dict(actor=actor, pos=pos)
            self.case['bots'].append(spec)
            self.add('bot.spawn', **spec)
        self.add('round.assign', actor='self', role=key)
        for actor, _, identity in bots:
            self.add('round.assign', actor=actor, role=identity)
        self.add('round.skip_safe')
        self.cam('first')
        self.wait(6)
        self.section = 'steps'
        self.read()
        self.check('role', key)
        self.check('round_phase', 'ACTIVE')

    def add(self, method, **args):
        self.n += 1
        self.step = f's{self.n:03d}'
        self.case[self.section].append(dict(jsonrpc='2.0', id=self.step, method=method,
            params=dict(run_id='live', case_id=self.cid, timeout_ms=120000 if method in
                        ('world.open','wait.ticks') else 45000, args=args)))

    def read(self):
        self.add('probe.read', fields=['role','round_phase','scale','position','bounding_box',
            'role_data','cooldowns','entity_flags','mob_effects','main_hand','bot_states','coins'])

    def check(self, field, value, op='eq', **kw):
        self.case['assertions'].append(dict(source='state_timeline.jsonl', step_id=self.step,
            field=field, op=op, expected=value, **kw))

    def scale(self, n, key='scale'):
        self.check(key, n, 'near', tolerance=0.01)

    def wait(self, ticks):
        self.add('wait.ticks', ticks=ticks)

    def cam(self, view):
        self.add('camera.set', view=view, yaw=0, pitch=0)

    def shots(self, tag):
        for view in ('first','third_front','third_back'):
            self.cam(view)
            self.wait(4)
            self.add('capture.shot', label=tag+'_'+view)

    def clip(self):
        self.add('capture.start', clip_id=self.cid, fps=4, duration_ms=25000)

    def end_clip(self):
        self.add('capture.stop', clip_id=self.cid)
        self.case['assertions'].append(dict(source='frames.jsonl', op='nonempty_contiguous',
            clip_id=self.cid, on_gap='needs_review'))

    def tap(self, *keys):
        self.add('input.tap', keys=list(keys))
        self.wait(6)
        self.read()

    def save(self):
        self.section='cleanup'
        for action in TEMPLATE['cleanup']:
            self.add(action['method'], **action['params']['args'])
        for field, value in [('restored',True),('keys_down',[]),('active_clips',[]),('case_bots',[])]:
            self.check(field, value)
        self.path.parent.mkdir(exist_ok=True)
        self.path.write_text(json.dumps(self.case,ensure_ascii=False,indent=2)+'\n')
        written[self.cid] = self.path.parent.name

def size(rid, small):
    sc=Scenario(rid,'small' if small else 'big')
    sc.scale(1)
    sc.shots('before')
    sc.clip()
    keys=('SHIFT','G') if small else ('G',)
    target=0.67 if small else 2
    sc.tap(*keys)
    sc.scale(target)
    sc.shots('active')
    sc.tap(*keys)
    sc.scale(target)
    sc.end_clip()
    if small:
        sc.wait(205)
        sc.read()
        sc.scale(1)
        sc.tap(*keys)
        sc.scale(1)
        sc.shots('expired_cd')
    else:
        sc.shots('repeat')
    sc.save()

def phantom(cancel):
    sc=Scenario('R132','cancel' if cancel else 'expire')
    hide='entity_flags.invisible'
    sc.check(hide, False)
    sc.shots('before')
    sc.clip()
    sc.tap('G')
    sc.check(hide, True)
    sc.shots('active')
    if cancel:
        sc.tap('G')
        sc.end_clip()
        sc.read()
    else:
        sc.end_clip()
        sc.wait(605)
        sc.read()
    sc.check(hide,False)
    sc.check('cooldowns.role',0,'gt')
    sc.shots('ended')
    sc.tap('G')
    sc.check(hide,False)
    sc.save()

def ant(shrink):
    targets=[('QaPeer',[-7.5,-60,0],'starrailexpress:civilian'),
             ('QaTwo',[8,-60,0],'starrailexpress:civilian'),
             ('QaThree',[0,-60,-8.5],'starrailexpress:civilian')]
    sc=Scenario('R201','shrink' if shrink else 'boundary',targets)
    def check(active):
        sc.scale(0.55 if shrink and active else 1)
        for actor,pos,_ in targets:
            sc.check('positions.'+actor,pos)
            sc.scale(1.35 if active and not shrink and actor!='QaThree' else 1,
                     f'bot_states.{actor}.scale')
    check(False)
    sc.shots('before')
    sc.clip()
    if shrink:
        sc.tap('SHIFT','G')
        sc.check('role_data.habi_role_port.ANT_MAN.currentSkillType','SHRINK')
        check(False)
    sc.tap('G')
    check(True)
    sc.shots('active')
    sc.tap('G')
    check(True)
    sc.end_clip()
    sc.wait(902)
    sc.read()
    check(False)
    sc.tap('G')
    check(False)
    sc.shots('expired_cd')
    sc.save()

def main():
    for small in (False,True):
        for rid in ('R083','R254'):
            size(rid,small)
        ant(small)
        phantom(small)
    import extensions
    extensions.build(Scenario)
    print(len(written),'scenarios',len(set(written.values())),'batches')

if __name__=='__main__':
    main()
