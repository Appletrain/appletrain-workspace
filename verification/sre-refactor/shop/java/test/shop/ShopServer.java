package test.shop;

import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.SREConfig;
import io.wifi.starrailexpress.api.SREGameModes;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.api.registry.RolePacks;
import io.wifi.starrailexpress.api.replay.GameReplayData;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.game.GameUtils;
import io.wifi.starrailexpress.game.ShopContent;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import net.fabricmc.api.DedicatedServerModInitializer;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.phys.AABB;
import org.agmas.noellesroles.game.roles.innocence.singer.SingerPlayerComponent;
import org.agmas.noellesroles.init.ModEffects;
import org.agmas.noellesroles.init.ModItems;
import org.agmas.noellesroles.role.ModRoles;
import test.shop.ShopSignals.Signal;

import java.io.IOException;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;

import static test.shop.ShopSignals.require;

/** One disposable GameTest world. The only listener is on loopback. */
public final class ShopServer implements DedicatedServerModInitializer, FabricGameTest {
    private final ShopSignals.Report report = new ShopSignals.Report();
    private final Set<String> clients = Boolean.getBoolean("shop.other")
            ? Set.of("SreBuyer", "SreOther") : Set.of("SreBuyer");
    private final Map<String, String> signals = new ConcurrentHashMap<>();
    private GameTestHelper test;
    private ServerLevel world;
    private ServerPlayer buyer;
    private boolean legacy;
    private long initialRevision;
    private List<String> originalPacks;
    private String phase = "JOIN";
    private int ticks;

    @Override public void onInitializeServer() {
        ServerLifecycleEvents.SERVER_STARTING.register(s -> s.setMotd("Appletrain shop test"));
    }

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 18000)
    public void shop(GameTestHelper test) {
        this.test = test;
        world = test.getLevel();
        var server = world.getServer();
        try {
            require(SREConfig.instance().balanceProfile.name().equals("CLASSIC"), "Requires CLASSIC");
            server.getPlayerList().maxPlayers = clients.size();
            server.setUsesAuthentication(false);
            world.getGameRules().getRule(GameRules.RULE_FALL_DAMAGE).set(false, server);
            GameLifecycleEvents.ALLOW_GAME_END.register((level, winner, loose) -> level != world);
            ServerPlayNetworking.registerGlobalReceiver(Signal.TYPE, (packet, context) -> {
                var name = context.player().getGameProfile().getName();
                if (clients.contains(name)) signals.put(name, packet.step());
            });
            server.getConnection().startTcpServerListener(InetAddress.getByName("127.0.0.1"), ShopSignals.port());
            report.note("Listening on loopback. Expected " + clients);
            Files.writeString(Path.of("listening"), "ok");
            test.runAfterDelay(1, this::tick);
        } catch (Exception | AssertionError error) {
            fail(error);
        }
    }

    private void tick() {
        try {
            Thread.sleep(50);
            require(++ticks < (phase.equals("JOIN") ? 7200 : 1800), "Timeout at " + phase + ", signals=" + signals);
            require(!signals.containsValue("FAILED"), "Client failed at " + phase);
            if (!advance()) test.runAfterDelay(1, this::tick);
        } catch (Exception | AssertionError error) {
            fail(error);
        }
    }

    private void fail(Throwable error) {
        report.note("Failed at " + phase + " " + error);
        report.write("FAILED");
        SRE.LOGGER.error("[shop-probe] {}", phase, error);
        for (var player : world.players()) {
            if (ServerPlayNetworking.canSend(player, Signal.TYPE)) ServerPlayNetworking.send(player, new Signal("FAILED"));
        }
        test.fail("Shop " + phase + " " + error);
    }

    private void next(String step) {
        phase = step;
        ticks = 0;
        report.note("Phase " + step);
        report.write("RUNNING");
    }

    private void tell(String step) { ServerPlayNetworking.send(buyer, new Signal(step)); }
    private boolean received(String step) { return step.equals(signals.get("SreBuyer")); }

    private boolean advance() throws IOException {
        if (!phase.equals("JOIN") && !phase.equals("ACK")) {
            require(world.players().contains(buyer), "Buyer disconnected");
        }
        switch (phase) {
            case "JOIN" -> {
                if (!signals.keySet().containsAll(clients)) return false;
                require(world.players().size() == clients.size(), "Unexpected client count");
                buyer = world.players().stream().filter(p -> p.getGameProfile().getName().equals("SreBuyer"))
                        .findFirst().orElseThrow();
                legacy = received("HELLO_LEGACY");
                require(legacy || received("HELLO"), "Invalid buyer handshake");
                if (clients.size() == 2) require("OTHER".equals(signals.get("SreOther")), "Invalid observer");
                initialRevision = RolePacks.revision();
                var base = ShopContent.getShopEntries(ModRoles.SINGER_ID);
                require(base.size() == 5 && "disc_5".equals(base.getLast().offerId()), "Expected original five discs");
                report.note("CLASSIC legacy=" + legacy + " revision=" + initialRevision);
                start();
                tell("FIRST");
                next(legacy ? "LEGACY" : "PAID");
            }
            case "LEGACY" -> {
                if (!received("DENIED")) return false;
                checkSale(false);
                finish();
            }
            case "PAID" -> {
                if (!received("PRESSED")) return false;
                checkSale(true);
                tell("CAPTURE");
                next("ARMED");
            }
            case "ARMED" -> {
                if (!received("ARMED")) return false;
                checkSale(true);
                reorder();
                require(RolePacks.hasPending() && RolePacks.revision() == initialRevision, "Hot reload bypassed round lock");
                GameUtils.finalizeGame(world);
                next("BOUNDARY");
            }
            case "BOUNDARY" -> {
                if (RolePacks.revision() == initialRevision || RolePacks.hasPending()) return false;
                var live = ShopContent.getShopEntries(ModRoles.SINGER_ID);
                require(live.size() == 4 && "disc_5".equals(live.getFirst().offerId()) && live.getFirst().price() == 500,
                        "Changed role catalog did not activate");
                report.note("Activated revision " + RolePacks.revision() + " first slot now disc_5");
                start();
                tell("REORDERED");
                next("STALE");
            }
            case "STALE" -> {
                if (!received("STALE")) return false;
                checkSale(false);
                tell("CURRENT");
                next("CURRENT");
            }
            case "CURRENT" -> {
                if (!received("BOUGHT")) return false;
                checkSale(true);
                tell("VERIFY");
                next("VERIFY");
            }
            case "VERIFY" -> {
                if (!received("VERIFIED")) return false;
                checkSale(true);
                finish();
            }
            case "RESTORE" -> {
                if (RolePacks.hasPending() || ticks < 2) return false;
                var restored = ShopContent.getShopEntries(ModRoles.SINGER_ID);
                require(restored.size() == 5 && "disc_5".equals(restored.getLast().offerId()),
                        "Original catalog was not restored");
                report.note("Original five offers restored");
                for (var player : world.players()) ServerPlayNetworking.send(player, new Signal("DONE"));
                next("ACK");
            }
            case "ACK" -> {
                if (!clients.stream().allMatch(name -> "ACK".equals(signals.get(name)))) return false;
                report.note("All client assertions acknowledged");
                report.write("PASS");
                test.succeed();
                return true;
            }
            default -> throw new IllegalStateException(phase);
        }
        return false;
    }

    private void start() {
        var area = AreasWorldComponent.KEY.get(world);
        area.mapName = "shop_probe";
        area.mapDisplayName = "Shop probe";
        area.setRoomCount(clients.size());
        area.setPlayArea(new AABB(-64, -64, -64, 64, 320, 64));
        for (int x = -4; x <= 4; x++) for (int z = -4; z <= 4; z++) {
            world.setBlockAndUpdate(new BlockPos(x, 80, z), Blocks.STONE.defaultBlockState());
        }
        for (var player : world.players()) {
            player.setGameMode(GameType.ADVENTURE);
            player.teleportTo(player == buyer ? 0.5 : 2.5, 81, 0.5);
            player.fallDistance = 0;
        }
        var mode = new SREMurderGameMode(SREGameModes.MURDER_ID, 400, 1) {
            @Override public void beforeInitializeGame(ServerLevel level, SREGameWorldComponent game, List<ServerPlayer> players) {}
            @Override public void initializeGame(ServerLevel level, SREGameWorldComponent game, List<ServerPlayer> players) {
                for (var player : players) game.addRole(player, player == buyer ? ModRoles.SINGER : TMMRoles.CIVILIAN, false);
            }
        };
        GameUtils.setForcedReadyPlayers(world.players().stream().map(ServerPlayer::getUUID).toList());
        GameUtils.trueStartGame(world, mode, 400);
        GameUtils.initializeGame(world);
        var game = SREGameWorldComponent.KEY.get(world);
        require(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE && game.getRole(buyer) == ModRoles.SINGER,
                "Singer was not assigned");
        game.syncRoles();
        buyer.removeEffect(ModEffects.SAFE_TIME);
        buyer.getCooldowns().removeCooldown(ModItems.SINGER_MUSIC_DISC);
        SingerPlayerComponent.KEY.get(buyer).init();
        SREPlayerShopComponent.KEY.get(buyer).initializeBalance(2000);
        checkSale(false);
    }

    private void checkSale(boolean paid) {
        var shop = SREPlayerShopComponent.KEY.get(buyer);
        var singer = SingerPlayerComponent.KEY.get(buyer);
        var sales = SRE.REPLAY_MANAGER.currentReplayData.getTimeline().stream()
                .filter(e -> e.getType() == GameReplayData.EventType.STORE_BUY && buyer.getUUID().equals(e.getSourcePlayer()))
                .toList();
        report.note("balance=" + shop.balance + " spent=" + shop.getTotalCost() + " musicType=" + singer.musicType
                + " purchases=" + sales.size());
        require(shop.balance == (paid ? 1500 : 2000) && shop.getTotalCost() == (paid ? 500 : 0)
                && singer.musicType == (paid ? 5 : -1) && sales.size() == (paid ? 1 : 0), "Wrong delivery or debit");
        if (paid) {
            var replay = sales.getFirst();
            require(ModRoles.SINGER_ID.toString().equals(replay.text_a) && "disc_5".equals(replay.text_b)
                    && "500".equals(replay.getMessage()), "Unexpected replay identity");
        }
    }

    private void reorder() throws IOException {
        var server = world.getServer();
        var repo = server.getPackRepository();
        originalPacks = List.copyOf(repo.getSelectedIds());
        var pack = Files.createDirectories(server.getWorldPath(LevelResource.DATAPACK_DIR).resolve("shop_reorder"));
        Files.writeString(pack.resolve("pack.mcmeta"), """
                {"pack":{"pack_format":48,"description":"Shop test only"}}
                """);
        var data = Files.createDirectories(pack.resolve("data/noellesroles/sre_roles"));
        Files.writeString(data.resolve("singer.json"), """
                {"load_mode":"merge","components":{"starrailexpress:shop_catalog":{"entries":[
                  {"item":"noellesroles:singer_music_disc","cost":500,"offer_id":"disc_5"},
                  {"item":"noellesroles:singer_music_disc","cost":100,"offer_id":"disc_4"},
                  {"item":"noellesroles:singer_music_disc","cost":100,"offer_id":"disc_3"},
                  {"item":"noellesroles:singer_music_disc","cost":100,"offer_id":"disc_2"}
                ]}}}
                """);
        repo.reload();
        var packs = new ArrayList<>(originalPacks);
        packs.add("file/" + pack.getFileName());
        reload(packs);
    }

    private void reload(List<String> packs) {
        var server = world.getServer();
        var future = server.reloadResources(packs);
        server.managedBlock(future::isDone);
        future.join();
    }

    private void finish() {
        GameUtils.finalizeGame(world);
        if (originalPacks != null) reload(originalPacks);
        next("RESTORE");
    }
}
