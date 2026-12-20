package test;

import com.habitrain.core.api.role.v3.MechanicIds;
import io.wifi.starrailexpress.api.registry.RoleAssets;
import io.wifi.starrailexpress.api.registry.RoleDiagnostics;
import io.wifi.starrailexpress.api.registry.RolePacks;
import io.wifi.starrailexpress.contract.combat.WeaponCombatEvents;
import io.wifi.starrailexpress.contract.role.RoleBehaviorEvents;
import org.agmas.noellesroles.component.ModComponents;
import org.agmas.noellesroles.game.roles.innocence.voodoo.VoodooPlayerComponent;
import org.agmas.noellesroles.game.roles.killer.executioner.ExecutionerPlayerComponent;
import org.agmas.noellesroles.content.effects.TimeStopEffect;
import org.agmas.noellesroles.client.PointerClientHandle;
import org.agmas.noellesroles.role.ModRoles;
import org.agmas.noellesroles.init.ModEffects;
import net.minecraft.world.effect.MobEffectInstance;
import io.wifi.starrailexpress.contract.state.SafeSparseRoleSlotKey;
import net.minecraft.client.multiplayer.PlayerInfo;
import com.habitrain.core.api.role.v3.client.RoleInventoryPanelSpec;
import net.minecraft.network.chat.Component;
import com.habitrain.core.api.OptionVoteApi;
import com.habitrain.core.api.VoteOption;
import com.habitrain.core.api.item.BoundItemApi;
import com.habitrain.core.api.client.session.ClientSessionLifecycle;
import com.habitrain.core.scene.client.ClientReplayBoard;
import com.habitrain.core.scene.client.ReplayHistoryClient;
import com.habitrain.core.scene.client.replay.ReplayHistoryScreen;
import io.wifi.starrailexpress.client.gui.screen.ingame.LimitedInventoryScreen;
import net.minecraft.client.gui.screens.ConnectScreen;
import net.minecraft.client.multiplayer.ServerData;
import net.minecraft.client.multiplayer.resolver.ServerAddress;
import com.habitrain.core.client.config.ClientVisualPreferences;
import com.habitrain.core.client.gui.AppleRoleArchiveScreen;
import org.lwjgl.glfw.GLFW;
import com.habitrain.lottery.api.player.HabiLotteryApi;
import com.habitrain.lottery.daily.shop.DailyShopService;
import com.google.gson.JsonParser;
import com.kghua.npcai.service.*;
import com.cowboymod.knife.client.YiyiBladeActionClient;
import net.minecraft.client.gui.components.*;
import com.habitrain.lottery.client.gui.SkinWardrobeScreen;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.SREGameModes;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.game.data.MapConfig;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.core.registries.Registries;
import net.minecraft.world.Difficulty;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;


import io.wifi.starrailexpress.game.GameUtils;
import io.wifi.starrailexpress.event.OnGameStarted;
import io.wifi.starrailexpress.event.OnGameEnd;
public class WorkspaceRound implements ClientModInitializer {
    // This client uses a new flat world and an isolated loopback host. Never use production saves.
    private final SREMurderGameMode mode = new SREMurderGameMode(SRE.id("phase_zero_round"), 400, 1);
    private final String prefix = "phase3_" + UUID.randomUUID() + "_";
    private final Path report = Path.of("round.txt");
    private java.util.List<String> skinsToPreview=new java.util.ArrayList<>();
    private int previewIndex=0;
    private int visit = 0, stage = 0, frames = 0;
    private boolean previous;
    private static final boolean HOST = Boolean.getBoolean("closeout.host");
    private static final String RUN = System.getProperty("closeout.run", UUID.randomUUID().toString());
    private static final Path portFile = Path.of("..", RUN+".port").toAbsolutePath();
    private static final Path catalogFile = Path.of("..", RUN+".catalog").toAbsolutePath();
    private static final Path stopFile = Path.of("..", RUN+".stop").toAbsolutePath();
    private volatile boolean voted;
    private int finishedNotifications;
    private int playFrames;
    private UUID roundId;
    private long hold;
    private volatile boolean exercised;
    private static final SafeSparseRoleSlotKey<String> probe=SafeSparseRoleSlotKey.create(SRE.id("slot_probe"),String.class,()->"created","no allocation");
    private long generation;
    private Process host;
    private final java.util.Set<UUID> artificial = new java.util.HashSet<>(), seen = new java.util.HashSet<>();
    private java.util.Map<UUID,PlayerInfo> roster;
    private int page;

    @SuppressWarnings("unchecked")
    private void openRoster(Minecraft client) throws Exception {
        String fieldName=net.fabricmc.loader.api.FabricLoader.getInstance().getMappingResolver()
                .mapFieldName("intermediary", "net.minecraft.class_634", "field_3693", "Ljava/util/Map;");
        var field=client.getConnection().getClass().getDeclaredField(fieldName);
        field.setAccessible(true);
        roster=(java.util.Map<UUID,PlayerInfo>)field.get(client.getConnection());
        seen.clear();page=0;
        for(int i=0;i<40;i++){
            var id = UUID.randomUUID();
            artificial.add(id);
            roster.put(id,new PlayerInfo(new com.mojang.authlib.GameProfile(id,"Slot"+i),false) {
                @Override public net.minecraft.client.resources.PlayerSkin getSkin(){
                    return net.minecraft.client.resources.DefaultPlayerSkin.get(getProfile().getId());
                }
            });
        }
        client.setScreen(LimitedInventoryScreen.create(client.player));
        check(client.screen.getClass().getSimpleName().equals("TicketInventoryScreen"),"inventory factory");
    }

    private boolean checkRoster(Minecraft client) {
        var screen=client.screen;
        check(screen instanceof LimitedInventoryScreen,"inventory closed early");
        var buttons=screen.children().stream().filter(Button.class::isInstance).map(Button.class::cast).toList();
        var avatars=buttons.stream().filter(b->b.getClass().getName().endsWith("$PanelPlayerWidget")).toList();
        check(avatars.size()==8,"avatar count "+avatars.size());
        for(var b:avatars){
            check(b.visible && b.active && b.getX()>=0 && b.getY()>=0 && b.getX()+b.getWidth()<=screen.width
                && b.getY()+b.getHeight()<=screen.height,"avatar off screen");
            b.onPress();
        }
        check(seen.size()==8*(page+1),"selection mismatch "+seen.size());
        if(++page<5){
            var next=buttons.stream().filter(b->b.getMessage().getString().equals(Component.translatable("hud.pagination.next").getString())).findFirst().orElseThrow();
            check(next.visible && next.active && next.getY()+next.getHeight()<=screen.height,"next off screen");
            next.onPress();return false;
        }
        check(seen.equals(artificial),"did not see 40 profiles");
        SRE.LOGGER.info("[acceptance] 40 synthetic avatars selected across 5 pages, GUI {}",client.getWindow().getGuiScale());
        artificial.forEach(roster::remove);artificial.clear();roster=null;
        return true;
    }
    private void launchHost() throws Exception {
        var info = ProcessHandle.current().info();
        var command = new java.util.ArrayList<>(List.of(info.arguments().orElseThrow()));
        command.add(0, info.command().orElseThrow());
        command.add(1,"-Dcloseout.host=true");
        command.add(2,"-Dcloseout.run="+RUN);
        if(command.contains("--username")) command.set(command.indexOf("--username")+1, "TestHost");
        else {command.add("--username"); command.add("TestHost");}
        if(command.contains("--width")) command.set(command.indexOf("--width")+1, "800");
        if(command.contains("--height")) command.set(command.indexOf("--height")+1, "500");
        var dir=Files.createDirectories(Path.of("..","closeout-host").toAbsolutePath());
        host=new ProcessBuilder(command).directory(dir.toFile()).redirectErrorStream(true)
            .redirectOutput(dir.resolve("host.log").toFile()).start();
        Runtime.getRuntime().addShutdownHook(new Thread(()->{
            write(stopFile,"stop");
            try { if(!host.waitFor(45,TimeUnit.SECONDS)) host.destroy(); } catch (InterruptedException ignored) {}
        }));
    }
    private volatile int starts, ends;
    private volatile String role;
    private CompletableFuture<Void> session;
    private long deadline;
    @Override public void onInitializeClient() {
        SREGameModes.registerGameMode(mode);
        RoleInventoryPanelSpec.Registry.register(new RoleInventoryPanelSpec.PlayerAvatarGridSpec(
            SRE.id("probe"), 0, Component.literal("Probe"), p->!artificial.isEmpty(),
            (p,id,alive)->artificial.contains(id),RoleInventoryPanelSpec.AvatarBadgeRenderer.NONE,(p,id)->seen.add(id)));
        ClientSessionLifecycle.registerParticipant("closeoutProbe",ctx->{if(ctx.trigger()==ClientSessionLifecycle.ResetTrigger.ROUND_ENDED)finishedNotifications++;SRE.LOGGER.info("[acceptance] reset {} integrated={} generation={}",ctx.trigger(),ctx.integratedServerActive(),ctx.connectionGenerationId());});
        io.wifi.starrailexpress.contract.match.GameLifecycleEvents.ALLOW_GAME_END.register(
            (level,winner,loose)->level.getGameTime()>=hold);
        OnGameStarted.EVENT.register(level -> {
            hold=level.getGameTime()+88;
            var game = SREGameWorldComponent.KEY.get(level);
            role = String.valueOf(game.getRole(level.players().getFirst()));
            try {
                var p=level.players().getFirst();
                check(probe.peek(p)==null && probe.getOrDefault(p).equals("no allocation"),"peek");
                check(probe.getOrCreate(p).equals("created"),"slot init");
                CompletableFuture.runAsync(()->{
                    try {probe.getOrCreate(p); throw new AssertionError("async write accepted");}
                    catch(IllegalStateException correct){}
                }).join();
                probe.clear(p);check(probe.peek(p)==null,"clear");
                SRE.LOGGER.info("[acceptance] real slot backend and thread guard passed");
                var profile = io.wifi.starrailexpress.SREConfig.instance().balanceProfile;
                boolean production = profile == io.wifi.starrailexpress.SREConfig.BalanceProfile.PRODUCTION_V5;
                check(profile.name().equals(System.getProperty("closeout.profile", "PRODUCTION_V5"))
                        && io.wifi.starrailexpress.game.ProductionBalance.enabled() == production
                        && (io.wifi.starrailexpress.game.ProductionBalance.preset() != null) == production,
                        "Unexpected client preset or override " + profile);
                SRE.LOGGER.info("[acceptance] client profile={} override={}", profile.name(), production);
                var original=game.getRole(p);
                var roles=io.wifi.starrailexpress.api.TMMRoles.ROLES;
                SRE.LOGGER.info("[acceptance] registered {} roles {}",roles.size(),roles.keySet().stream().collect(java.util.stream.Collectors.groupingBy(x->x.getNamespace(),java.util.stream.Collectors.counting())));
                for (var roleId : java.util.List.of("reimu","bounty_hunter","kira","shion","josuke","pig")) {
                    var entry=roles.get(net.minecraft.resources.ResourceLocation.parse("pathsrole:"+roleId));
                    check(entry!=null && entry.getSparseSlotKey()!=null, "unregistered paths role " + roleId);
                }
                var pigSlot=org.agmas.pathsrole.cca.PathsroleComponents.PIG_PLAYER_KEY;
                if (pigSlot.peek(p)==null) {
                    check(pigSlot.getOrCreate(p)==io.wifi.starrailexpress.api.SparseRoleSlotKey.registered(pigSlot).peek(p),"wrong backing");
                    pigSlot.clear(p);
                    check(pigSlot.peek(p)==null,"pig slot not cleared");
                }
                SRE.LOGGER.info("[acceptance] 6 paths roles and safe slot passed");
                io.wifi.starrailexpress.cca.AreasWorldComponent.KEY.get(level).setPlayArea(p.getBoundingBox().inflate(10,3,10));
                {
                    var cop=com.habi.roleport.role.catalog.CorruptCopRole.INSTANCE;
                    var vampire=com.habi.roleport.role.catalog.VampireRole.INSTANCE;
                    check(cop!=null && vampire!=null,"role port registration");
                    game.addRole(p,cop,false);
                            var field=com.habitrain.lottery.record.MatchDetailRecorder.class.getDeclaredField("LIVE_LEDGER");
                            field.setAccessible(true);
                            var ledger=(com.habitrain.lottery.record.MatchDetailRecorder.Ledger)field.get(null);
                            var shop=io.wifi.starrailexpress.cca.SREPlayerShopComponent.KEY.get(p);
                            var id=p.getUUID();int total=shop.balance;
                            check(ledger.isTracking(),"not tracking");
                            for(var category:io.wifi.starrailexpress.contract.economy.EconomyEvents.LedgerCategory.values()) {
                                int amount=switch(category){case ROLE_SKILL_COST,SHOP_PURCHASE,THEFT_OR_ROBBERY -> -1;default -> 5;};
                                int actual=shop.mutateBalance(amount,category,SRE.id("probe"),null);
                                total+=actual;
                                var acc=ledger.snapshot(id);
                                check(actual!=0 && acc!=null,"missing entry "+category);
                                int calculated=acc.initialCoins+acc.naturalCoins+acc.taskCoins+acc.killAndPickupCoins+acc.otherGainCoins-acc.shopSpentCoins-acc.otherSpentCoins;
                                SRE.LOGGER.info("[acceptance] {} delta={} expected={} ledger={} sum={} shop={}",category,actual,total,acc.finalBalance,calculated,shop.balance);
                                check(acc.finalBalance==total && total==shop.balance && calculated==total,"balance mismatch "+category);
                            }

                    var state=com.habi.roleport.role.component.PortComponents.CORRUPT_COP.getOrCreate(p);
                    state.init();state.purchaseSuppressor();
                    var shot=new WeaponCombatEvents.GunFireContext(p,net.minecraft.world.InteractionHand.MAIN_HAND,new net.minecraft.world.item.ItemStack(io.wifi.starrailexpress.index.TMMItems.REVOLVER),SRE.id("revolver"),p.getEyePosition(),p.getLookAngle(),null,level.getGameTime(),WeaponCombatEvents.GunKind.REVOLVER,0);
                    var result=WeaponCombatEvents.BEFORE_GUN_FIRE.invoker().onBeforeGunFire(shot,WeaponCombatEvents.FireVerdict.Proceed.defaults(null));
                    check(result instanceof WeaponCombatEvents.FireVerdict.Proceed v && v.suppressSound() && v.suppressMuzzleFlash() && v.suppressTracer(),"suppression "+result);
                    state.toggleSuppressor();
                    check(WeaponCombatEvents.BEFORE_GUN_FIRE.invoker().onBeforeGunFire(shot,WeaponCombatEvents.FireVerdict.Proceed.defaults(null)) instanceof WeaponCombatEvents.FireVerdict.Proceed v && !v.suppressSound(),"restore audio");
                    SRE.LOGGER.info("[acceptance] suppressor on/off passed");
                    game.addRole(p,vampire,false);
                    if (com.habi.roleport.role.component.moon_duel.MoonDuelWorldComponent.get(level)==null) {
                        com.habi.roleport.role.component.moon_duel.MoonDuelWorldComponent.start(level,2);
                    }
                    var duel=com.habi.roleport.role.component.moon_duel.MoonDuelWorldComponent.get(level);
                    var active=duel.getClass().getDeclaredField("moonDuelActive");active.setAccessible(true);
                    var target=duel.getClass().getDeclaredField("vampireUUID");target.setAccessible(true);
                    check(!RoleBehaviorEvents.HANDCUFF_IMMUNITY.invoker().immune(p,null),"immune outside duel");
                    active.setBoolean(duel,true);target.set(duel,p.getUUID());
                    check(RoleBehaviorEvents.HANDCUFF_IMMUNITY.invoker().immune(p,null),"not immune during duel");
                    active.setBoolean(duel,false);target.set(duel,null);
                    SRE.LOGGER.info("[acceptance] moon duel cuff immunity only in duel passed");
                }
                game.addRole(p,ModRoles.VOODOO,false);
                var voodoo=VoodooPlayerComponent.KEY.getOrCreate(p);
                voodoo.init();UUID id=UUID.randomUUID();voodoo.setTarget(id);
                check(id.equals(voodoo.target),"voodoo target");
                game.addRole(p,ModRoles.EXECUTIONER,false);
                var exec=ExecutionerPlayerComponent.KEY.getOrCreate(p);
                exec.init();exec.setTarget(p.getUUID());exec.unlockShop();
                check(exec.shopUnlocked && !p.getUUID().equals(exec.target),"executioner");
                game.addRole(p,ModRoles.SWAPPER,false);
                var sw=ModComponents.SWAPPER.getOrCreate(p);
                sw.init();sw.startSwap(id,id);check(!sw.isSwapping,"duplicate swap");
                sw.startSwap(p.getUUID(),id);check(!sw.isSwapping,"self swap");
                game.addRole(p,ModRoles.PUPPETEER,false);
                game.isSkillAvailable=true;
                p.removeEffect(ModEffects.SAFE_TIME);p.removeEffect(ModEffects.SKILL_BANED);p.removeEffect(ModEffects.SKILL_FREEZED);
                var puppet=ModComponents.PUPPETEER.getOrCreate(p);
                puppet.init();
                check(puppet.collectBody(id,6) && puppet.canUsePuppetAbility() && !puppet.collectBody(id,6),"puppet collect");
                game.addRole(p,org.agmas.pathsrole.init.ModRoles.SHION,false);
                var shionShop=io.wifi.starrailexpress.cca.SREPlayerShopComponent.KEY.get(p);
                int before=shionShop.balance;
                var cost=io.wifi.starrailexpress.contract.economy.EconomyEvents.LedgerCategory.ROLE_SKILL_COST;
                shionShop.mutateBalance(-before-55,cost,SRE.id("probe"),null);
                check(shionShop.balance==-55,"debt "+shionShop.balance);
                shionShop.mutateBalance(20,cost,SRE.id("probe"),null);
                check(shionShop.balance==-55,"debt income "+shionShop.balance);
                game.addRole(p,org.agmas.pathsrole.init.ModRoles.REIMU,false);
                for (var mech: java.util.List.of(MechanicIds.DUEL,MechanicIds.DEVOUR,MechanicIds.CUPID_LINK,MechanicIds.OOB_FORCE_KILL))
                    check(MechanicIds.isImmune(p,org.agmas.pathsrole.init.ModRoles.REIMU_ID,mech), "no immunity "+mech);
                SRE.LOGGER.info("[acceptance] shion -55, income veto, 4 reimu immunities passed");
                game.addRole(p,original,true);
                SRE.LOGGER.info("[acceptance] voodoo target, executioner shop, invalid swap guards, puppet collect passed");
                check(TimeStopEffect.tryTriggerStart(p,12,Component.literal("Test")) && !TimeStopEffect.tryTriggerStart(p,12,Component.literal("Test")),"time stop");
                check(p.hasEffect(ModEffects.TIME_STOP) && TimeStopEffect.canMovePlayers.contains(p.getUUID()),"caster exemption");
                p.addEffect(new MobEffectInstance(ModEffects.POINTER,60));
                p.addEffect(new MobEffectInstance(ModEffects.TWO_DIMENSIONAL_CAMERA,60));
                SRE.LOGGER.info("[acceptance] time stop active, repeat rejected");
                exercised=true;
            }catch(Throwable e){ SRE.LOGGER.error("[acceptance] skill assertion",e); }
            starts++;
            SRE.LOGGER.info("[acceptance] started {} role {}", starts, role);
        });
        io.wifi.starrailexpress.event.client.OnGameFinishedClient.EVENT.register(()->{
            var con=Minecraft.getInstance().getConnection();
            SRE.LOGGER.info("[acceptance] finished event con={} active={}",con,com.habitrain.core.client.ClientConnectionSession.isCurrent(con));
        });
        OnGameEnd.EVENT.register((level, game) -> {
            SRE.LOGGER.info("[acceptance] end: local players {} online {}",level.players().size(),level.getServer().getPlayerList().getPlayers().stream().map(p->p.level().dimension().location().toString()).toList());
            ends++;
            SRE.LOGGER.info("[acceptance] ended {}", ends);
        });
        deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(780);
        ClientTickEvents.END_CLIENT_TICK.register(client -> {
            if (stage == -1) return;
            try {
                check(System.nanoTime() < deadline, "timeout stage " + stage + " screen " + client.screen);
                if (session != null) {
                    if (!session.isDone()) return;
                    session.join();
                    session = null;
                }
                if (HOST) {
                    if (Files.exists(stopFile)) { stage=-1; client.stop(); return; }
                    if (stage==0 && client.isGameLoadFinished() && client.getOverlay()==null) {
                        client.options.framerateLimit().set(20);
                        open(client,"loopback");
                        stage++;
                    } else if (stage==1 && client.level!=null && client.player!=null && client.screen==null && ++frames>20) {
                        var server=client.getSingleplayerServer();
                        session=server.submit(()->{
                            try {
                                var address=java.net.InetAddress.getByName("127.0.0.1");
                                int port;
                                try(var socket=new java.net.ServerSocket(0,1,address)){ port=socket.getLocalPort(); }
                                server.setUsesAuthentication(false);
                                server.getConnection().startTcpServerListener(address,port);
                                write(catalogFile, RoleDiagnostics.snapshotHash());
                                write(portFile,"127.0.0.1:"+port);
                                SRE.LOGGER.info("[acceptance] loopback ready");
                            } catch(IOException e){throw new UncheckedIOException(e);}
                        });
                        stage++;
                    }
                    return;
                }
                if (host!=null) check(host.isAlive(),"loopback host exited");
                if (stage==0 && client.isGameLoadFinished() && client.getOverlay()==null) {
                    client.options.guiScale().set(visit%4==2?4:3);
                    client.resizeDisplay();
                    client.options.framerateLimit().set(60);
                    SRE.LOGGER.info("[acceptance] window {}x{} gui {}",client.getWindow().getWidth(),client.getWindow().getHeight(),client.getWindow().getGuiScale());
                    check(client.getWindow().getWidth()==1920 && client.getWindow().getHeight()==1080,"window size");
                    String methodName=net.fabricmc.loader.api.FabricLoader.getInstance().getMappingResolver()
                            .mapMethodName("intermediary", "net.minecraft.class_310", "method_24287", "()Ljava/lang/String;");
                    var title=Minecraft.class.getDeclaredMethod(methodName);title.setAccessible(true);
                    check(title.invoke(client).toString().contains("StarRailExpress 5.1.0"),"wrong window title");

                    if (visit==0) {
                        if(host==null && !Boolean.getBoolean("closeout.externalHost")) launchHost();
                        var min=io.wifi.starrailexpress.api.GameMode.class.getDeclaredField("minPlayerCount");
                        min.setAccessible(true);
                        min.setInt(SREGameModes.MURDER,1);
                    }
                    generation=ClientSessionLifecycle.currentGenerationId();
                    open(client,"phase3_"+visit);
                    stage++;
                } else if(stage==1 && client.level!=null && client.player!=null && client.screen==null) {
                    if (++frames<60) return;
                    check(!ClientSessionLifecycle.isGenerationValid(generation),"stale generation");
                    var cosmetics = io.wifi.starrailexpress.contract.client.ClientCosmetics.current();
                    check(cosmetics.visibleHatOwner(client.player, null) == null, "hat revealed to unknown viewer");
                    check(cosmetics.disableScreenShake() == io.wifi.starrailexpress.SREClientConfig.instance().disableScreenShake,
                            "client preferences not available");
                    check(io.wifi.starrailexpress.api.role.RoleClient.game()
                            == io.wifi.starrailexpress.cca.SREGameWorldComponent.KEY.get(client.level), "stale role world");
                    if (visit>0) {
                        var server=client.getSingleplayerServer();
                        session=server.submit(()->{
                            var p=server.overworld().players().getFirst();
                            p.addEffect(new MobEffectInstance(ModEffects.POINTER,80));
                            p.addEffect(new MobEffectInstance(ModEffects.TWO_DIMENSIONAL_CAMERA,80));
                        });
                        stage=41;frames=0;return;
                    }
                    ClientVisualPreferences.setLowMotionEnabled(false);
                    com.habitrain.core.client.gui.ArchiveProbe.verify(client);
                    var suika = io.wifi.starrailexpress.api.RoleSkill.getDefinitions(
                            net.minecraft.resources.ResourceLocation.parse("b_js:suika"));
                    check(suika.size() == 2 && suika.stream().allMatch(skill -> skill.showOnHud()
                            && skill.cooldownTicks() == 1200 && !skill.withTarget()
                            && net.minecraft.client.resources.language.I18n.exists(skill.nameKey()))
                            && !suika.getFirst().shifted() && suika.getLast().shifted(), "Suika HUD catalog");
                    SRE.LOGGER.info("[acceptance] Suika client HUD bindings and labels passed");
                    client.setScreen(new AppleRoleArchiveScreen(null));
                    stage=8; frames=0;
                } else if(stage==8 && ++frames>=16) {
                    check(client.screen instanceof AppleRoleArchiveScreen && client.screen.keyPressed(GLFW.GLFW_KEY_F6,0,0),"role archive F6");
                    check(ClientVisualPreferences.isLowMotionEnabled(),"F6 did not enable low motion");
                    client.options.screenEffectScale().set(0.0D);
                    SRE.LOGGER.info("[acceptance] F6 low motion {}, effects {}", ClientVisualPreferences.isLowMotionEnabled(),client.options.screenEffectScale().get());
                    stage=9; frames=0;
                } else if(stage==9 && ++frames>=16) {
                    var defs = com.habitrain.lottery.api.skin.HabiSkinApi.registrations();
                    var providers = defs.stream().map(def -> com.habitrain.lottery.api.skin.HabiSkinApi.providerOf(def.type(), def.id()).orElse("?")).distinct().toList();
                    SRE.LOGGER.info("[acceptance] {} skins from {}",defs.size(),providers);
                    check(providers.contains("habitrain_skins") && providers.contains("pifu"),"missing skin pack");
                    skinsToPreview.addAll(java.util.List.of("back/elytra","hat/spring_hat","revolver/usp_s","bat/baguette","knife/t_knife","knife/ct_knife","knife/astral_wand"));
                    for(var type:java.util.List.of("back","hat","revolver","knife")) {
                        defs.stream().filter(def->type.equals(def.type()) && "pifu".equals(com.habitrain.lottery.api.skin.HabiSkinApi.providerOf(def.type(),def.id()).orElse("")))
                            .filter(def->!type.equals("knife") || def.id().contains("mcs")).findFirst().ifPresent(def->skinsToPreview.add(def.type()+"/"+def.id()));
                    }
                    skinsToPreview.add("knife/yiyi_blade");
                    client.setScreen(new SkinWardrobeScreen(null));
                    frames=0;
                    stage=10;
                } else if(stage==10 && ++frames>=30) {
                    var screen=(SkinWardrobeScreen)client.screen;
                    var search=(EditBox)screen.children().stream().filter(EditBox.class::isInstance).findFirst().orElseThrow();
                    var pair=skinsToPreview.get(previewIndex++).split("/");
                    var field=screen.getClass().getDeclaredField("tabs");field.setAccessible(true);
                    int idx=java.util.List.of("knife","revolver","bat","grenade","hat","back").indexOf(pair[0]);
                    var tab=(AbstractWidget)((java.util.List<?>)field.get(screen)).get(idx);
                    check(screen.mouseClicked(tab.getX()+tab.getWidth()/2,tab.getY()+tab.getHeight()/2,0),"tab click");
                    search.setValue(pair[1]);
                    var selected=screen.getClass().getDeclaredField("selected");selected.setAccessible(true);
                    if(!pair[1].equals(selected.get(screen))){
                        var visible=screen.getClass().getDeclaredField("visible");visible.setAccessible(true);
                        boolean found=false;
                        for(Object entry:(java.util.List<?>)visible.get(screen)){
                            var item=entry.getClass().getDeclaredMethod("id");item.setAccessible(true);
                            if(pair[1].equals(item.invoke(entry))){found=true;break;}
                        }
                        check(found,"skin missing "+pair[1]);selected.set(screen,pair[1]);
                        var update=screen.getClass().getDeclaredMethod("refreshSelectedEntry");update.setAccessible(true);update.invoke(screen);
                    }
                    SRE.LOGGER.info("[acceptance] wardrobe expected {} selected {}",pair[1],selected.get(screen));
                    check(pair[1].equals(selected.get(screen)),"wrong wardrobe selection");
                    frames=0; stage=previewIndex<skinsToPreview.size()?10:11;
                } else if(stage==11 && ++frames>=30) {
                    var screen=(SkinWardrobeScreen)client.screen;
                    var actions=screen.children().stream().filter(w->w.getClass().getName().contains("YiyiBladeWardrobe")).toList();
                    SRE.LOGGER.info("[acceptance] wardrobe found {} actions, widgets {}",actions.size(),screen.children().stream().filter(AbstractWidget.class::isInstance).map(w->((AbstractWidget)w).getMessage().getString()).toList());
                    check(actions.size()==1, "missing Yiyi button");
                    var b=(AbstractWidget)actions.getFirst();
                    int x=b.getX()+b.getWidth()/2,y=b.getY()+b.getHeight()/2;
                    previous=YiyiBladeActionClient.localEnabled();
                    check(b.visible && b.active && x>=0 && x<screen.width && y>=0 && y<screen.height && screen.mouseClicked(x,y,0), "button click");
                    SRE.LOGGER.info("[acceptance] clicked {} at {},{}",b.getMessage().getString(),x,y);
                    frames=0; stage=12;
                } else if(stage==12 && ++frames>=30) {
                    check(previous!=YiyiBladeActionClient.localEnabled(), "no acknowledgement");
                    SRE.LOGGER.info("[acceptance] toggle ack {}",YiyiBladeActionClient.localEnabled());
                    client.screen.onClose();
                    var player=client.player;
                    var saved=player.getMainHandItem();
                    var gun=new net.minecraft.world.item.ItemStack(io.wifi.starrailexpress.index.TMMItems.REVOLVER);
                    gun.set(com.habitrain.lottery.skin.SkinComponents.SKIN,"revolver/kg_revolver");
                    player.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND,gun);
                    var model=new net.minecraft.client.model.PlayerModel<net.minecraft.client.player.AbstractClientPlayer>(client.getEntityModels().bakeLayer(net.minecraft.client.model.geom.ModelLayers.PLAYER),false);
                    model.rightArm.xRot=8;model.rightSleeve.xRot=9;
                    io.wifi.starrailexpress.contract.client.PlayerPoseRenderRegistry.AFTER_SETUP.invoker().apply(model,player,0,0,player.tickCount+0.25f,0,0);
                    SRE.LOGGER.info("[acceptance] revolver arm={} sleeve={}",model.rightArm.xRot,model.rightSleeve.xRot);
                    check(model.rightArm.xRot==model.rightSleeve.xRot && model.rightArm.xRot!=8,"arm not posed");
                    player.setItemInHand(net.minecraft.world.InteractionHand.MAIN_HAND,saved);
                    var countdown=com.cowboymod.WesternCowboyComponent.DuelState.COUNTDOWN;
                    var fighting=com.cowboymod.WesternCowboyComponent.DuelState.FIGHTING;
                    com.cowboymod.client.CowboyDuelClientState.apply(new com.cowboymod.network.CowboyDuelSyncS2C(countdown.ordinal(),10,100,0,1));
                    com.cowboymod.client.CowboyDuelClientState.tickClient();
                    check(com.cowboymod.client.CowboyDuelClientState.getCountdownTicks()==9,"duel countdown");
                    com.cowboymod.client.CowboyDuelClientState.apply(new com.cowboymod.network.CowboyDuelSyncS2C(fighting.ordinal(),0,100,0,1));
                    com.cowboymod.client.CowboyDuelClientState.tickClient();
                    check(com.cowboymod.client.CowboyDuelClientState.getDuelTimerTicks()==99,"duel timer");
                    com.cowboymod.client.CowboyDuelClientState.clear();
                    check(com.cowboymod.client.CowboyDuelClientState.getShieldLayers()==0,"duel cleanup");
                    SRE.LOGGER.info("[acceptance] duel client countdown, fighting and cleanup passed");
                    client.options.guiScale().set(4);
                    client.resizeDisplay();
                    openRoster(client); frames=0; stage=44;
                } else if(stage==44 && ++frames>5) {
                    frames=0;
                    if(!checkRoster(client)) return;
                    client.screen.onClose();
                    if (client.getWindow().getGuiScale()==4) {
                        client.options.guiScale().set(visit%4==2?4:3);
                        client.resizeDisplay();
                        openRoster(client);
                    } else stage=13;
                } else if(stage==13 && client.screen==null && ++frames>=10) {
                    var server=client.getSingleplayerServer();
                    SRE.LOGGER.info("[acceptance] lobby, GUI {}", client.getWindow().getGuiScale());
                    session=server.submit(()->{
                        var world=server.overworld();
                        var player=world.players().getFirst();
                        var stack=new net.minecraft.world.item.ItemStack(net.minecraft.world.item.Items.APPLE);
                        BoundItemApi.markTemporaryBound(stack,1);
                        check(BoundItemApi.isDropOrContainerBlocked(stack),"binding failed");
                        if(visit<0){
                        var pool=CrateQuotaBridge.poolInfo("woodland");
                        var quotas=CrateQuotaBridge.quotaOf("woodland");
                        check(GreenAppleShopBridge.rows(player).isEmpty(),"fresh world should have all items disabled");
                        var shop=JsonParser.parseString(DailyShopService.snapshotJson()).getAsJsonObject().getAsJsonObject("config");
                        shop.getAsJsonArray("items").get(0).getAsJsonObject().addProperty("enabled", true);
                        check(DailyShopService.apply(shop.toString()),"enable test offer: "+DailyShopService.lastError());
                        var offers=GreenAppleShopBridge.rows(player);
                        var board=new com.google.gson.JsonObject();
                        DailySourcesBridge.populate(player, board);
                        SRE.LOGGER.info("[acceptance] pool={} quotas={} shop={} offers={} board={}",pool.get("available"),quotas.size(),GreenAppleShopBridge.open(),offers.size(),board.keySet());
                        check(pool.get("available").getAsBoolean() && quotas.size()>0 && offers.size()>0 && board.has("tasks"), "NPC board empty");
                        var item=offers.get(0).getAsJsonObject();
                        var offerId=item.get("id").getAsString();
                        int price=item.get("price").getAsInt();
                        HabiLotteryApi.setGreenApples(player, price);
                        String stale=GreenAppleShopBridge.buy(player, offerId, price-1);
                        int before=HabiLotteryApi.getGreenApples(player);
                        String result=GreenAppleShopBridge.buy(player, offerId, price);
                        int after=HabiLotteryApi.getGreenApples(player);
                        SRE.LOGGER.info("[acceptance] offer={} stale={} before={} buy={} after={}",offerId,stale,before,result,after);
                        check("price_changed".equals(stale) && before==price && "ok".equals(result) && after==0, "purchase mismatch");
                        }
                        check(OptionVoteApi.start(world,"phase3_mode",List.of(new VoteOption("murder","Murder"),new VoteOption("stay","Stay")),2,
                                result -> voted="murder".equals(result.winnerId()) && !result.randomPick()),"vote failed");
                        check(OptionVoteApi.cast(world,player,"murder"),"cast failed");
                    });
                    stage=14; frames=0;
                } else if(stage==14 && voted && ++frames>=15){
                    var server=client.getSingleplayerServer();
                    session=server.submit(()->{
                        var world=server.overworld();
                        var player=world.players().getFirst();
                        var area=io.wifi.starrailexpress.cca.AreasWorldComponent.KEY.get(world);
                        area.mapName="phase1";area.mapDisplayName="Phase1";
                        area.setPlayArea(player.getBoundingBox().inflate(10,3,10));
                        GameUtils.setForcedReadyPlayers(List.of(player.getUUID()));
                        GameUtils.trueStartGame(world,SREGameModes.MURDER,400);
                        check(SREGameWorldComponent.KEY.get(world).getGameStatus()==SREGameWorldComponent.GameStatus.STARTING, "round rejected");
                    });
                    frames=0;
                    stage=2;
                } else if(stage==2 && starts>0) {
                    check(starts==1 && role!=null && !role.equals("null"), "role missing or round repeated");
                    client.options.guiScale().set(visit%4==2?4:3);
                    client.resizeDisplay();
                    SRE.LOGGER.info("[acceptance] GUI {}", client.getWindow().getGuiScale());
                    check(exercised,"server skill assertion failed");
                    stage=43;frames=0;
                } else if(stage==41 && ++frames>4) {
                    if(!PointerClientHandle.isMovementYawLocked(client.player)) {check(frames<80,"pointer not active");return;}
                    client.player.moveRelative(0.01f, new net.minecraft.world.phys.Vec3(1,0,0.2));
                    check(Double.isFinite(client.player.getDeltaMovement().x),"pointer movement");
                    SRE.LOGGER.info("[acceptance] pointer locked, wrapped movement ok");
                    var server=client.getSingleplayerServer();
                    session=server.submit(()->{
                        var p=server.overworld().players().getFirst();
                        p.removeEffect(ModEffects.POINTER);
                        p.removeEffect(ModEffects.TWO_DIMENSIONAL_CAMERA);
                    });
                    stage=42;frames=0;
                } else if(stage==42 && ++frames>12){
                    check(!PointerClientHandle.isMovementYawLocked(client.player),"pointer not cleared");stage=13;frames=0;
                } else if(stage==43 && ends>0){
                    if(frames==20){var con=client.getConnection();SRE.LOGGER.info("[acceptance] after end con={} active={} screen={} level={}",con,com.habitrain.core.client.ClientConnectionSession.isCurrent(con),client.screen,client.level.dimension().location());}
                    check(++frames<350,"end transition timed out after "+frames+" frames: "+finishedNotifications);
                    if (finishedNotifications<visit/2+1 || frames<160) return;
                    check(ends==1 && finishedNotifications==visit/2+1,"wrong end or finish count");
                    stage=3;frames=0;
                } else if(stage==15 && ++frames>20) {
                    if(client.screen instanceof LimitedInventoryScreen) client.screen.onClose();
                    stage=3;frames=0;
                } else if(stage==3 && ends>0 && ++frames>=80) {
                    var server=client.getSingleplayerServer();
                    session=server.submit(()->{
                        var status=SREGameWorldComponent.KEY.get(server.overworld()).getGameStatus();
                        check(starts==1 && ends==1 && !GameUtils.isGameStarted && status==SREGameWorldComponent.GameStatus.INACTIVE,"bad final state "+status);
                    });
                    stage++;
                } else if(stage==4) {
                    roundId=ClientReplayBoard.availableRound();
                    if(!ClientReplayBoard.mapAvailable()||roundId==null||roundId.equals(new UUID(0,0))) {
                        check(++frames<490,"round unavailable "+roundId);return;
                    }
                    client.setScreen(ReplayHistoryScreen.open(null,roundId.toString(),false));
                    stage=16;frames=0;
                } else if(stage==16) {
                    var phase=ReplayHistoryClient.phase(roundId);
                    if(++frames%60==0) SRE.LOGGER.info("[acceptance] replay {} {}",roundId,phase);
                    check(frames<700,"replay not available "+phase);
                    if(phase!=ReplayHistoryClient.Phase.READY || ++playFrames<32)return;
                    check(client.screen instanceof ReplayHistoryScreen,"replay screen lost");
                    client.screen.onClose();
                    check(finishedNotifications==visit/2+1,"missing or repeated finish: "+finishedNotifications);
                    SRE.LOGGER.info("[acceptance] replay READY {}",roundId);
                    stage=17;
                } else if(stage==17) {
                    client.level.disconnect();
                    client.disconnect(new TitleScreen());
                    stage=5;
                } else if(stage==5 && client.level==null && client.getConnection()==null) {
                    if(visit<10) {
                        if(!Files.exists(portFile))return;
                        var addr=Files.readString(portFile);
                        stage=18; frames=0;
                        generation=ClientSessionLifecycle.currentGenerationId();
                        ConnectScreen.startConnecting(new TitleScreen(),client,ServerAddress.parseString(addr),
                           new ServerData("Loopback",addr,ServerData.Type.OTHER),false,null);
                        return;
                    }
                    write(stopFile,"stop");
                    check(finishedNotifications == 6, "Expected six independent round endings");
                    write(report,"PASS");
                    stage=-1;
                    client.stop();
                } else if(stage==18 && client.player!=null && client.level!=null && ++frames>65) {
                    check(!client.hasSingleplayerServer() && !ClientSessionLifecycle.isGenerationValid(generation),"wrong multiplayer state");
                    check(RolePacks.loaded() && !RolePacks.diagnostics().isEmpty(), "Missing multiplayer role catalog");
                    String hash = RoleDiagnostics.snapshotHash();
                    check(hash.equals(Files.readString(catalogFile)), "Role catalog differs from loopback host");
                    RolePacks.diagnostics().forEach((id, entry) -> {
                        check(entry.definition() != null, "Rejected synced role " + id);
                        check(RoleAssets.get(id) != null, "Missing client role asset " + id);
                    });
                    SRE.LOGGER.info("[acceptance] role catalog matched {} roles {}", RolePacks.diagnostics().size(), hash);
                    SRE.LOGGER.info("[acceptance] joined local multiplayer {}",visit+1);
                    openRoster(client);stage=19;frames=0;
                } else if(stage==19 && ++frames>5) {
                    frames=0;
                    if(!checkRoster(client))return;
                    if(client.screen instanceof LimitedInventoryScreen) client.screen.onClose();
                    client.level.disconnect(); client.disconnect(new TitleScreen());
                    stage=20;
                } else if(stage==20 && client.level==null && client.getConnection()==null){
                    visit+=2;stage=frames=starts=ends=playFrames=0;role=null;voted=exercised=false;
                    SRE.LOGGER.info("[acceptance] switching to singleplayer {}",visit);
                }
            } catch (Throwable t) {
                SRE.LOGGER.error("[acceptance] probe failure", t);
                write(report, "FAILED "+t);
                stage=-1;
                client.stop();
            }
        });
    }
    private void open(Minecraft client, String map) {
        client.options.pauseOnLostFocus = false;
        client.options.renderDistance().set(3);
        client.options.simulationDistance().set(5);
        String name = prefix + map;
        var flows = client.createWorldOpenFlows();
        if (visit == -1) {
            flows.openWorld(name, () -> { throw new AssertionError("Could not reopen " + name); });
            return;
        }
        var config = new MapConfig();
        config.maps = List.of(new MapConfig.MapEntry(map, map, map, "0xFFFFFFFF", 10));
        Path directory = client.getLevelSource().getLevelPath(name);
        check(!Files.exists(directory), "Refusing to overwrite a save");
        write(directory.resolve("train_vote_maps.json"), MapConfig.gson.toJson(config));
        var settings = new LevelSettings(name, GameType.CREATIVE, false, Difficulty.PEACEFUL, true,
                new GameRules(), WorldDataConfiguration.DEFAULT);
        flows.createFreshLevel(name, settings, new WorldOptions(123, false, false),
                registries -> registries.registryOrThrow(Registries.WORLD_PRESET).getOrThrow(WorldPresets.FLAT)
                        .createWorldDimensions(), new TitleScreen());
    }

    private static void write(Path path, String text) {
        try {
            Files.createDirectories(path.toAbsolutePath().getParent());
            Files.writeString(path, text);
        } catch (IOException failure) {
            throw new UncheckedIOException(failure);
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
}
