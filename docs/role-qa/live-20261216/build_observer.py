"""Build an isolated QA harness for a local observer. Pass the path to agent-qa."""
from pathlib import Path
import tempfile,shutil,sys,subprocess
qa=Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix='dual-') as scratch:
    root=Path(scratch)/'agent-qa'/'qa-harness'
    shutil.copytree(qa/'qa-harness/src',root/'src')
    shutil.copy2(qa/'qa-harness/build-cached.sh',root)
    shutil.copy2(qa.parent/'classpath.txt',root.parent.parent)
    file=root/'src/main/java/local/audit/Harness.java'
    source=file.read_text()
    assert source.count('game.frames++;')==1
    source=source.replace('game.frames++;','game.frames++;\n        game.dual();')
    source=source.replace('    private boolean atTitle()',r'''
    private long lastSample;
    private boolean started;
    private void dual() {
        String mode=System.getenv("QA_DUAL");
        if (mode==null || client.level==null || client.player==null) return;
        Path shared=reportsRoot.getParent().getParent().getParent().resolve("pair");
        Path flag=shared.resolve("record");
        try {
            if (mode.equals("host") && server!=null && world!=null && !started) {
                started=true;
                var host=server;
                host.execute(() -> {
                    try {
                        if(host.isPublished() || !host.getWorldPath(LevelResource.ROOT).normalize().endsWith("AuditWorld")) return;
                        host.getConnection().startTcpServerListener(java.net.InetAddress.getByName("127.0.0.1"),28571);
                        host.setUsesAuthentication(false);
                        Files.writeString(shared.resolve("ready"),"AuditWorld");
                    } catch(Exception ex) { ex.printStackTrace(); }
                });
            }
            if (!Files.isRegularFile(flag) || frames%2!=0 || System.nanoTime()-lastSample<260000000L) return;
            lastSample=System.nanoTime();
            String label=Files.readString(flag).trim();
            if (!label.matches("[A-Za-z0-9_-]{1,64}")) return;
            if (mode.equals("host")) {
                var host=server;
                host.execute(() -> {
                    var observer=host.getPlayerList().getPlayerByName("AuditObserver");
                    if(observer!=null && observer.distanceToSqr(0,-60,7)>0.04)
                        observer.teleportTo(host.overworld(),0,-60,7,180,0);
                });
                Files.writeString(shared.resolve("step"),caseId+"_"+step+"_"+ticks);
            } else {
                client.player.setYRot(180); client.player.setXRot(0);
            }
            String name=label+"_"+mode+"_"+System.currentTimeMillis()+".png";
            var row=event(obj("file",name,"view",Input.view(client),"time_ms",System.currentTimeMillis(),
                    "game_tick",client.level.getGameTime(),"position",xyz(client.player.position()),
                    "players",client.level.players().stream().map(p->p.getName().getString()).toList(),
                    "host_step",Files.exists(shared.resolve("step"))?Files.readString(shared.resolve("step")):""));
            try(var pixels=net.minecraft.client.Screenshot.takeScreenshot(client.getMainRenderTarget())) {
                pixels.writeToFile(shared.resolve(name));
            }
            Files.writeString(shared.resolve(mode+".jsonl"),row.toString()+"\n",StandardOpenOption.CREATE,StandardOpenOption.APPEND);
        } catch(Exception ex) { ex.printStackTrace(); }
    }
    private boolean atTitle()''')
    file.write_text(source)
    subprocess.run(['bash','build-cached.sh'],cwd=root,check=True)
    shutil.copy2(root/'build/libs/qa-harness-1.0.0.jar',Path(tempfile.gettempdir())/'observer.jar')
