"""Extend the isolated test harness. Use the normal changeModifier command only in the private host world."""
from pathlib import Path
import shutil,sys,tempfile,subprocess
base=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as temp:
    work=Path(temp)
    b=(base/'build_observer.py').read_text()
    b=b.replace('260000000L','400000000L').replace('+".png"','+".jpg"').replace('pixels.writeToFile(shared.resolve(name));','''
                int w=pixels.getWidth(),h=pixels.getHeight();
                var rgb=new java.awt.image.BufferedImage(w,h,java.awt.image.BufferedImage.TYPE_INT_RGB);
                for(int y=0;y<h;y++) for(int x=0;x<w;x++) {
                    int v=pixels.getPixelRGBA(x,y);
                    rgb.setRGB(x,y,((v&255)<<16)|(v&65280)|((v>>16)&255));
                }
                javax.imageio.ImageIO.write(rgb,"jpg",shared.resolve(name).toFile());''')
    b=b.replace('client.player.setYRot(180);', '''
                Path key=shared.resolve("action");
                if (Files.isRegularFile(key)) {
                    String cmd=Files.readString(key).trim();
                    Files.delete(key);
                    if(cmd.equals("G") || cmd.equals("E"))
                        input.keys("input.tap",obj("keys",java.util.List.of(cmd)));
                    else if(java.util.List.of("first","third_back","third_front").contains(cmd))
                        input.camera(obj("view",cmd,"yaw",180,"pitch",0));
                    else throw new IllegalArgumentException();
                    Files.writeString(shared.resolve("actions.jsonl"),obj("case",label,"action",cmd,"game_tick",client.level.getGameTime(),"time_ms",System.currentTimeMillis()).toString()+"\\n",StandardOpenOption.CREATE,StandardOpenOption.APPEND);
                }
                client.player.setYRot(180);''')
    (work/'build_observer.py').write_text(b)
    p=(base/'build_pair.py').read_text().replace('pair-v2.jar','pair-v3.jar')
    patch='''    modify('JsonObject skipSafe(JsonObject args) {',"""
    JsonObject skipSafe(JsonObject args) {
        if (args.has("qa_modifier")) {
            allowed(args,"qa_modifier","operation");
            String key=text(args,"qa_modifier"),op=text(args,"operation");
            require("host".equals(System.getenv("QA_DUAL")) && self.getGameProfile().getName().equals("AuditPlayer"),"private_qa_only");
            require(key.matches("[a-z0-9_]+:[a-z0-9_]+") && (op.equals("add")||op.equals("remove")),"invalid_params");
            var srv=level.getServer();
            srv.getCommands().performPrefixedCommand(srv.createCommandSourceStack(),"changeModifier AuditPlayer "+key+" "+op);
            return obj("modifiers",modifiersFor(self),"operation",op);
        }
    """)
    modify('"modifiers",modifiersFor(self),"traitor"',"""
        "registered_modifiers",((Collection<?>)field(type("org.agmas.harpymodloader.modifiers.HMLModifiers"),"MODIFIERS")).stream().map(m->call(m,"identifier").toString()).toList(),
        "modifiers",modifiersFor(self),"traitor" """)
'''
    p=p.replace('    other.write_text(body)',patch+'    other.write_text(body)')
    (work/'build_pair.py').write_text(p)
    subprocess.run([sys.executable,str(work/'build_pair.py'),str(Path(sys.argv[1]).resolve())],check=True)
    shutil.copy2(work/'pair-v3.jar',Path(tempfile.gettempdir())/'pair-v3.jar')
