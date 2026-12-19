"""Build the second-pass observer harness in temporary storage, from the unmodified QA sources."""
from pathlib import Path
import os,sys,subprocess,tempfile
base=Path(__file__).resolve().parent
source=Path(sys.argv[1]).resolve()
assert source.name=='agent-qa'
tool=base/'build_observer.py'
if not tool.is_file():tool=base.parent/'audit-20261216/build_observer.py'
patch=tool.read_text()
assert patch.count("file.write_text(source)")==1
patch=patch.replace("file.write_text(source)",'''file.write_text(source)
    other=file.with_name('World.java')
    body=other.read_text()
    def modify(old,new):
        global body
        assert body.count(old)==1, old
        body=body.replace(old,new)
    modify('if (name.equals("self")) return self;',"""
        if (name.equals("self")) return self;
        if (name.equals("AuditObserver") && "host".equals(System.getenv("QA_DUAL"))) {
            var peer = level.getServer().getPlayerList().getPlayerByName(name);
            require(peer!=null && !type(CARPET).isInstance(peer),"observer_offline");
            return peer;
        }
    """)
    modify('if (bots.contains(name)) {','if (bots.contains(name) || "AuditObserver".equals(name)) {')
    modify('clearTestModifiers();',"""
        clearTestModifiers();
        if ("host".equals(System.getenv("QA_DUAL"))) {
            var observer=level.getServer().getPlayerList().getPlayerByName("AuditObserver");
            if (observer!=null) {
                call(round,"removeRole",observer);
                observer.removeAllEffects();
                observer.getInventory().clearContent();
                observer.setGameMode(GameType.ADVENTURE);
            }
        }
    """)
    other.write_text(body)
''')
patch=patch.replace('observer.distanceToSqr(0,-60,7)','observer.distanceToSqr(0,-60,label.endsWith("_near") ? 3 : 7)').replace('host.overworld(),0,-60,7,180,0','host.overworld(),0,-60,label.endsWith("_near") ? 3 : 7,180,0')
patch=patch.replace('"players",client.level.players()', '''"local_scale",client.player.getScale(),"spectator",client.player.isSpectator(),
                    "creative",client.player.isCreative(),"entities",client.level.players().stream()
                       .map(p->obj("name",p.getName().getString(),"scale",p.getScale(),"hidden",p.isInvisibleTo(client.player),
                                  "invisible",p.isInvisible(),"pos",xyz(p.position()))).toList(),
                    "players",client.level.players()''')
patch=patch.replace("Path(tempfile.gettempdir())/'observer.jar'","Path.cwd()/'pair-v2.jar'")
with tempfile.TemporaryDirectory(dir=base) as work:
    script=Path(work)/'patch.py'
    script.write_text(patch)
    subprocess.run([sys.executable,str(script),str(source)],env=dict(os.environ,TMPDIR=work),check=True,cwd=base)
