"""Additional cases. Run this module locally after generate.py."""
from generate import Scenario, written

CIV='starrailexpress:civilian'
def peer(distance=2,role=CIV):
    return [('QaPeer',[0,-60,distance],role)]

def setup(rid,name,bots=()):
    sc=Scenario(rid,name,bots)
    sc.wait(22)
    sc.shots('before')
    sc.clip()
    sc.read()
    return sc

def during(sc):
    sc.shots('during')
    sc.end_clip()

def final(sc):
    sc.shots('after')
    sc.save()

def funds(sc,n):
    sc.add('state.set',actor='self',coins=n)
    sc.read()
    sc.check('coins',n)

def addons():
    sc=setup('R276','bind',peer(5))
    invis='entity_flags.invisible'
    sc.check(invis,True)
    sc.tap('G')
    sc.check('cooldowns.role',0)
    sc.check(invis,True)
    sc.add('bot.move',actor='QaPeer',pos=[0,-60,2])
    sc.cam('first')
    sc.wait(8)
    sc.tap('G')
    sc.wait(24)
    sc.read()
    sc.check('role_data.tulpa_comp.BoundPlayer',True,'exists')
    sc.check('role_data.sparse_slots.slots.tulpaaddon:tulpa_player.sync.Transformed',0)
    sc.check('role','tulpaaddon:tulpa')
    sc.check(invis,True)
    during(sc)
    sc.wait(24)
    sc.read()
    sc.check(invis,True)
    final(sc)

    sc=setup('R211','mark',peer(3)+[('QaTwo',[2,-60,5],CIV)])
    sc.check('shield',1)
    timer='role_data.habi_role_port.WEREWOLF.markRemainingTicks'
    sc.tap('G')
    sc.check(timer,550,'gt')
    during(sc)
    sc.add('bot.move',actor='QaPeer',pos=[-3,-60,3])
    sc.add('bot.move',actor='QaTwo',pos=[0,-60,4])
    sc.wait(106)
    sc.cam('first')
    sc.tap('G')
    sc.check(timer,550,'gt')
    final(sc)

    for rid,action in [('R216','echo'),('R223','retarget')]:
        sc=setup(rid,action,peer(3)+[('QaTwo',[3,-60,5],CIV),('QaThree',[-5,-60,2],CIV)])
        funds(sc,4)
        sc.tap('G')
        sc.check('coins',4)
        sc.check('cooldowns.role',0)
        funds(sc,5)
        sc.tap('G')
        sc.check('coins',0)
        during(sc)
        sc.tap('G')
        sc.check('coins',0)
        final(sc)

    for san in (69,70,71):
        sc=setup('R235','san'+str(san),peer())
        sc.add('state.set',actor='self',san=san)
        sc.read()
        sc.check('san',san/100,'near',tolerance=0.004)
        sc.tap('G')
        counter='role_data.sync_nbt.returnsLeft'
        sc.check(counter,0 if san>70 else 1)
        sc.check('san',san/100-(0.5 if san>70 else 0),'near',tolerance=0.02)
        during(sc)
        sc.wait(42)
        sc.tap('G')
        sc.check(counter,0 if san>70 else 1)
        final(sc)

    sc=setup('R247','still')
    sc.tap('G')
    sc.check('role_data.sync_nbt.skillEnd',0,'gt')
    sc.check(invis,False)
    sc.wait(25)
    sc.read()
    sc.check(invis,True)
    during(sc)
    sc.add('input.hold',keys=['D'],ticks=7)
    sc.read()
    sc.check(invis,False)
    sc.wait(32)
    sc.read()
    sc.check(invis,True)
    sc.wait(305)
    sc.read()
    sc.check(invis,False)
    final(sc)

    sc=setup('R253','stack',peer(5))
    sc.add('camera.set',view='first',yaw=-12,pitch=35)
    sc.wait(5)
    for n in (1,2):
        sc.tap('G')
        sc.check('charges',3-n)
        sc.check('trap_count',n)
    during(sc)
    sc.add('bot.move',actor='QaPeer',pos=[0.5,-60,2.5])
    sc.wait(8)
    sc.read()
    sc.check('peer_locked',True)
    sc.wait(310)
    sc.read()
    sc.check('peer_locked',False)
    final(sc)

    sc=setup('R263','prayer',peer(3))
    sc.add('state.set',actor='QaPeer',san=50)
    sc.read()
    sc.check('bot_states.QaPeer.san',0.5,'near',tolerance=0.01)
    sc.tap('G')
    sc.wait(46)
    sc.read()
    sc.check('bot_states.QaPeer.san',0.51,'gt')
    sc.check('cooldowns.role',0)
    sc.tap('G')
    during(sc)
    sc.wait(62)
    sc.read()
    sc.check('bot_states.QaPeer.san',0.57,'gt')
    sc.check('cooldowns.role',0)
    final(sc)

if __name__=='__main__':
    addons()
    print(written)
