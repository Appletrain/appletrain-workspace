"""One role using verified ability input followed by the actual window mouse button."""
from retry import *
sc=Scenario('R183','mixed',[('QaEast',[13,-60,2],CIV),('QaWest',[-13,-60,2],CIV)])
actor(sc)
sc.shots('before')
sc.cam('first')
sc.wait(4)
sc.clip()
sc.tap('G')
key='role_data.sparse_slots.slots.noellesroles:youlu.sync.freeCamActive'
sc.check(key,1)
for btn in ('Mouse3','F5','F5','F5'):
    sc.wait(27)
    sc.case.setdefault('display_actions',{})[sc.step]=['Host',btn]
    sc.read()
    if btn=='Mouse3':sc.check(key,0)
sc.tap('ESCAPE')
sc.add('ui.open',screen='none')
sc.wait(6)
sc.read()
sc.end_clip()
sc.shots('after')
sc.save()
