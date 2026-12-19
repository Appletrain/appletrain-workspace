package test;

import com.habitrain.core.api.OptionVoteApi;
import com.habitrain.core.api.TaskDefinition;
import com.habitrain.core.api.TaskInstance;
import com.habitrain.core.api.VoteOption;
import com.habitrain.core.task.TaskManager;
import com.habitrain.lottery.record.MatchDetailRecorder;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.SREConfig;
import io.wifi.starrailexpress.api.SREGameModes;
import io.wifi.starrailexpress.api.GameMode;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.cca.SREPlayerTaskComponent;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.event.OnGameEnd;
import io.wifi.starrailexpress.event.OnGameStarted;
import io.wifi.starrailexpress.game.GameUtils;
import net.exmo.sre.record.MatchRecordStore;
import net.fabricmc.api.DedicatedServerModInitializer;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.phys.AABB;

import java.io.IOException;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.TimeUnit;

/** A loopback-only Fabric GameTest server, two external clients, two complete rounds. */
public final class PairServer implements FabricGameTest, DedicatedServerModInitializer {
    private int starts, ends, round, exercised;
    private long hold;
    private boolean voted;
    private GameTestHelper helper;
    private ServerLevel world;
    private int catalogStep;
    private List<String> originalPacks;

    @Override public void onInitializeServer() {
        ServerLifecycleEvents.SERVER_STARTING.register(server -> server.setMotd("Appletrain pair test"));
    }

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 24000)
    public void play(GameTestHelper helper) throws IOException, ReflectiveOperationException {
        this.helper = helper;
        world = helper.getLevel();
        var server = world.getServer();
        check(SREConfig.instance().balanceProfile.name().equals(System.getProperty("pair.profile")), "Wrong preset");
        GameLifecycleEvents.ALLOW_GAME_END.register((level, winner, loose) -> level.getGameTime() >= hold);
        OnGameStarted.EVENT.register(level -> {
            starts++;
            hold = world.getGameTime() + 100;
        });
        OnGameEnd.EVENT.register((level, game) -> ends++);
        server.getPlayerList().maxPlayers = 2;
        // MatchReplayRecorder accepts only the registered instance. As in WorkspaceRound,
        // adapt its six-player minimum to the number of clients in this test-only JVM.
        var minimum = GameMode.class.getDeclaredField("minPlayerCount");
        minimum.setAccessible(true);
        minimum.setInt(SREGameModes.MURDER, 2);
        // Test worlds have no train platform under the lobby spawn.
        world.getGameRules().getRule(GameRules.RULE_FALL_DAMAGE).set(false, server);
        server.setUsesAuthentication(false);
        com.habitrain.core.role.config.PairDeclarations.capture();
        server.getConnection().startTcpServerListener(InetAddress.getByName("127.0.0.1"), Integer.getInteger("pair.port"));
        Files.writeString(Path.of("listening"), "ok");
        helper.runAfterDelay(1, this::tick);
    }

    private void tick() {
        try {
            // GameTest normally advances without wall-clock pacing. Give both clients 20 TPS.
            Thread.sleep(50);
            if (advance()) return;
            helper.runAfterDelay(1, this::tick);
        } catch (Exception error) {
            SRE.LOGGER.error("[pair] round {} failed", round, error);
            throw new IllegalStateException("Pair test at round " + round, error);
        }
    }

    private boolean advance() throws Exception {
        var game = SREGameWorldComponent.KEY.get(world);
        var players = world.players();
        if (!Files.exists(Path.of("../pair_one/joined")) || !Files.exists(Path.of("../pair_two/joined"))) return false;
        if (catalogStep < 5 && !catalogReady()) return false;
        check(players.size() == 2, "Expected two players");
        check(ends <= round && starts <= round, "Duplicate lifecycle events");
        if (round == ends) {
            if (round != 0) {
                var first = Path.of("../pair_one/replay" + round);
                var second = Path.of("../pair_two/replay" + round);
                if (!Files.exists(first) || !Files.exists(second)) return false;
                check(Files.readString(first).equals(Files.readString(second)), "Mismatched replay IDs");
                check(game.getGameStatus() == SREGameWorldComponent.GameStatus.INACTIVE && game.getRoles().isEmpty(),
                        "Uncleared roles");
                var records = MatchRecordStore.listWindowAsync(0, 10).orTimeout(5, TimeUnit.SECONDS).join();
                check(records.total() == round, "Expected one match record per round");
                SRE.LOGGER.info("[pair] round={} match={} replay={}", round, records.items().getFirst().matchId,
                        Files.readString(first));
                if (round == 2) {
                    Files.writeString(Path.of("passed"), "ok");
                    helper.succeed();
                    return true;
                }
            }
            round++;
            check(OptionVoteApi.start(world, "pair_" + round,
                    List.of(new VoteOption("murder", "Murder"), new VoteOption("stay", "Stay")), 3,
                    result -> voted = "murder".equals(result.winnerId()) && !result.randomPick()), "Vote rejected");
            for (var player : players) check(OptionVoteApi.cast(world, player, "murder"), "Vote failed");
        } else if (voted) {
            voted = false;
            var area = AreasWorldComponent.KEY.get(world);
            area.mapName = "pair";
            area.mapDisplayName = "Pair";
            area.setRoomCount(2);
            for (var player : players) {
                player.fallDistance = 0;
                player.setGameMode(GameType.ADVENTURE);
            }
            area.setPlayArea(new AABB(-64, -64, -64, 64, 320, 64));
            GameUtils.setForcedReadyPlayers(players.stream().map(ServerPlayer::getUUID).toList());
            GameUtils.trueStartGame(world, SREGameModes.MURDER, 400);
            check(game.getGameStatus() == SREGameWorldComponent.GameStatus.STARTING, "Start failed");
        } else if (starts == round && exercised < round && hold > world.getGameTime()) {
            for (var player : players) {
                game.addRole(player, TMMRoles.CIVILIAN, false);
                quest(player);
            }
            hold = world.getGameTime() + 90;
            exercised = round;
        }
        return false;
    }

    private static boolean both(String marker) {
        return Files.exists(Path.of("../pair_one", marker)) && Files.exists(Path.of("../pair_two", marker));
    }

    private boolean catalogReady() throws Exception {
        var server = world.getServer();
        var repo = server.getPackRepository();
        switch (catalogStep) {
            case 0 -> {
                if (!both("initial")) return false;
                var manager = com.habitrain.core.role.snapshot.RoleSnapshotManager.INSTANCE;
                Files.writeString(Path.of("initial"), manager.current().id().toString());
                originalPacks = List.copyOf(repo.getSelectedIds());
                var dir = server.getWorldPath(net.minecraft.world.level.storage.LevelResource.DATAPACK_DIR);
                var pack = Files.createDirectories(dir.resolve("pair_catalog"));
                Files.writeString(pack.resolve("pack.mcmeta"), """
                        {"pack":{"pack_format":48,"description":"Pair lobby projection"}}
                        """);
                var data = Files.createDirectories(pack.resolve("data/habitrain_core/sre_roles"));
                Files.writeString(data.resolve("flower_girl.json"), """
                        {"load_mode":"merge","spawn":{"min_players":19}}
                        """);
                repo.reload();
                var updated = new java.util.ArrayList<>(originalPacks);
                updated.add("file/" + pack.getFileName());
                reload(updated, "changed");
            }
            case 1 -> {
                if (!both("changed")) return false;
                Files.writeString(Path.of("leave"), "ok");
            }
            case 2 -> {
                if (world.players().size() != 1) return false;
                Files.writeString(Path.of("rejoin"), "ok");
            }
            case 3 -> {
                if (!Files.exists(Path.of("../pair_two/rejoined")) || world.players().size() != 2) return false;
                reload(originalPacks, "restored");
            }
            case 4 -> {
                if (!both("restored")) return false;
                SRE.LOGGER.info("[pair] both catalogs restored after reconnect and 15 native seats checked");
            }
            default -> throw new AssertionError("Unexpected catalog step");
        }
        return ++catalogStep == 5;
    }

    private void reload(List<String> packs, String marker) throws IOException {
        var server = world.getServer();
        var future = server.reloadResources(packs);
        server.managedBlock(future::isDone);
        future.join();
        var manager = com.habitrain.core.role.snapshot.RoleSnapshotManager.INSTANCE;
        check(manager.catalogRevision() == io.wifi.starrailexpress.api.registry.RolePacks.revision(),
                "Unpaired server catalog");
        Files.writeString(Path.of(marker), manager.current().id().toString());
    }

    private static void quest(ServerPlayer player) throws Exception {
        var tasks = TaskManager.getInstance();
        var task = new TaskInstance(new TaskDefinition.Builder("appletrain_pair_test", "probe").build());
        var component = SREPlayerTaskComponent.KEY.get(player);
        int streak = component.taskStreak;
        tasks.setActiveTask(player.getUUID(), task);
        task.setFulfilled(true);
        task.tick(player);
        check(task.isSucceeded(), "Task incomplete");
        tasks.handleTaskCompletion(player, task);
        tasks.handleTaskCompletion(player, task);
        check(component.taskStreak == streak + 1 && tasks.getActiveTask(player.getUUID()) == null, "Task settlement");
        var field = MatchDetailRecorder.class.getDeclaredField("LIVE_LEDGER");
        field.setAccessible(true);
        var ledger = (MatchDetailRecorder.Ledger) field.get(null);
        var account = ledger.snapshot(player.getUUID());
        int sum = account.initialCoins + account.naturalCoins + account.taskCoins + account.killAndPickupCoins
                + account.otherGainCoins - account.shopSpentCoins - account.otherSpentCoins;
        check(ledger.isTracking() && account.taskCoins > 0 && account.finalBalance == sum
                && sum == SREPlayerShopComponent.KEY.get(player).balance, "Quest ledger mismatch");
        SRE.LOGGER.info("[pair] quest reward={} balance={}", account.taskCoins, sum);
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new IllegalStateException(message);
    }
}
