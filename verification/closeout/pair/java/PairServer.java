package test;

import com.habitrain.core.api.OptionVoteApi;
import com.habitrain.core.api.TaskDefinition;
import com.habitrain.core.api.TaskInstance;
import com.habitrain.core.api.VoteOption;
import com.habitrain.core.game.sre.replay.PairReplay;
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
import io.wifi.starrailexpress.game.ShopContent;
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
import org.agmas.harpymodloader.component.WorldModifierComponent;
import org.agmas.harpymodloader.config.HarpyModLoaderConfig;
import org.agmas.noellesroles.game.modifier.NRModifiers;
import org.agmas.noellesroles.game.modifier.taxed.TaxedModifier;
import org.agmas.noellesroles.init.ModEffects;
import org.agmas.noellesroles.init.ModItems;
import org.agmas.noellesroles.role.ModRoles;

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
    private Path temporaryPack;
    private List<String> originalPacks;
    private final java.util.Set<String> history = new java.util.HashSet<>();
    private final java.util.Set<String> added = new java.util.HashSet<>();
    private final boolean legacyRecovery = Boolean.getBoolean("pair.legacyRecovery");
    private final boolean checkPurchases = Boolean.getBoolean("pair.checkPurchases");
    private final boolean taxControl = "tax_control".equals(System.getProperty("probe.variant"));
    private long restoredAnchor = -1;

    @Override public void onInitializeServer() {
        ServerLifecycleEvents.SERVER_STARTING.register(server -> server.setMotd("Appletrain pair test"));
    }

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 24000)
    public void play(GameTestHelper helper) throws IOException, ReflectiveOperationException {
        this.helper = helper;
        world = helper.getLevel();
        var server = world.getServer();
        String seed = System.getProperty("pair.previous", "");
        if (!seed.isEmpty()) {
            for (var key : seed.split(",", -1)) {
                check(history.add(java.util.UUID.fromString(key).toString()), "Duplicate previous record");
            }
        }
        check(!(legacyRecovery || checkPurchases) || !history.isEmpty(), "Recovery requires an archived board");
        check(!taxControl || !checkPurchases, "Tax control cannot fund a 50-coin purchase");
        // Fix the income fixture before the random role draw in this disposable server only.
        // The tax control then explicitly grants TAXED to one participant, reversing on round two.
        if (checkPurchases || taxControl) HarpyModLoaderConfig.HANDLER.instance().modifierMaximum = 0;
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
            if (round == 0 && !history.isEmpty()) {
                if (restoredAnchor < 0) {
                    restoredAnchor = PairReplay.anchor(history);
                    if (restoredAnchor < 0) return false;
                    Files.writeString(Path.of("anchor-prior"), Long.toString(restoredAnchor));
                }
                // GameTest creates a fresh primary clock even over a saved world. Only the old
                // binary needs a natural wait until its cross-restart anchor comparison is safe.
                long now = world.getServer().overworld().getGameTime();
                if (legacyRecovery && now <= restoredAnchor) return false;
                Files.writeString(Path.of("anchor-start"), Long.toString(now));
                check(recordIds().equals(history), "Baseline match history unavailable before play");
            }
            if (round != 0) {
                var first = Path.of("../pair_one/replay" + round);
                var second = Path.of("../pair_two/replay" + round);
                if (!Files.exists(first) || !Files.exists(second)) return false;
                check(Files.readString(first).equals(Files.readString(second)), "Mismatched replay IDs");
                check(game.getGameStatus() == SREGameWorldComponent.GameStatus.INACTIVE && game.getRoles().isEmpty(),
                        "Uncleared roles");
                var records = recordIds();
                check(records.containsAll(history) && records.containsAll(added)
                        && records.size() == history.size() + round, "Lost or duplicated match history");
                records.removeAll(history);
                records.removeAll(added);
                check(records.size() == 1, "Expected one match record per round");
                var current = records.iterator().next();
                check(current.equals(Files.readString(first)), "Replay is not the current settled match");
                long anchor = PairReplay.anchor(java.util.Set.of(current));
                check(anchor >= 0, "Current board not installed");
                Files.writeString(Path.of("anchor" + round), Long.toString(anchor));
                added.add(current);
                SRE.LOGGER.info("[pair] round={} match={} replay={}", round, current, Files.readString(first));
                Files.writeString(Path.of("match" + round), current);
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
            var modifiers = WorldModifierComponent.getInstance(world);
            ServerPlayer buyer = null;
            for (var player : players) {
                game.addRole(player, TMMRoles.CIVILIAN, false);
                if (!checkPurchases && !taxControl) continue;
                check(modifiers.getModifiers(player).isEmpty(), "Unexpected random modifier in fixed-income test");
                if (player.getGameProfile().getName().equals(round == 1 ? "pair_one" : "pair_two")) {
                    check(buyer == null, "Unexpected second buyer");
                    buyer = player;
                    check(game.getRole(player) == TMMRoles.CIVILIAN, "Missing original role");
                    game.addRole(player, ModRoles.DOCTOR, false);
                    check(game.getRole(player) == ModRoles.DOCTOR, "Role change rejected");
                    if (taxControl) modifiers.addModifier(player.getUUID(), NRModifiers.TAXED);
                }
            }
            check((checkPurchases || taxControl) == (buyer != null), "Missing expected buyer");
            // Complete role changes for both sides before either task can award killer-side income.
            for (var player : players) {
                boolean taxed = taxControl && player == buyer;
                if (checkPurchases || taxControl) check(TaxedModifier.shouldApplyTax(player) == taxed, "Tax state mismatch");
                var ledger = quest(player);
                if (checkPurchases || taxControl) {
                    check(ledger.snapshot(player.getUUID()).taskCoins == (taxed ? 37 : 50), "Task credit mismatch");
                }
                if (checkPurchases && player == buyer) purchase(player, ledger);
            }
            if (taxControl) Files.writeString(Path.of("tax" + round), "doctor 37 civilian 50");
            hold = world.getGameTime() + 90;
            exercised = round;
        }
        return false;
    }

    private static java.util.Set<String> recordIds() {
        var records = MatchRecordStore.listWindowAsync(0, 10).orTimeout(5, TimeUnit.SECONDS).join();
        var keys = new java.util.HashSet<String>();
        for (var row : records.items()) {
            check(keys.add(java.util.UUID.fromString(row.matchId.toString()).toString()), "Duplicate business key");
        }
        check(records.total() == keys.size(), "Missing record or fixture exceeds the ten-record window");
        return keys;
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
                Files.createDirectories(dir);
                temporaryPack = Files.createDirectory(dir.resolve("pair_catalog"));
                var pack = temporaryPack;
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
                // GameTest auto-discovers packs on reboot. Retain the fixture outside the saved world.
                check(!repo.getSelectedIds().contains("file/" + temporaryPack.getFileName()), "Probe pack still enabled");
                Files.move(temporaryPack, Path.of("completed-pair-catalog"));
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

    private static MatchDetailRecorder.Ledger quest(ServerPlayer player) throws Exception {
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
        return ledger;
    }

    private void purchase(ServerPlayer player, MatchDetailRecorder.Ledger ledger) throws IOException {
        // Exercise the same trusted in-process entry on both binaries. Spend only the quest award.
        var shop = SREPlayerShopComponent.KEY.get(player);
        var item = ModItems.ANTIDOTE_REAGENT;
        var entries = ShopContent.getShopEntries(ModRoles.DOCTOR_ID);
        check(entries.getFirst().stack().is(item) && entries.getFirst().price() == 50, "Changed doctor offer");
        var before = ledger.snapshot(player.getUUID());
        // Ledger.snapshot exposes the live accumulator, including mutations made by tryBuy.
        int openingBalance = before.finalBalance;
        int items = player.getInventory().countItem(item);
        check(before.shopBuyCount == 0 && before.shopSpentCoins == 0 && before.taskCoins == 50
                && shop.balance == openingBalance, "Unexpected opening ledger");
        player.removeEffect(ModEffects.SAFE_TIME);
        SRE.LOGGER.info("[pair] purchase preflight phase={} alive={} banned={} visible={} eligible={} cooldown={}",
                SREGameWorldComponent.KEY.get(player.level()).getGameStatus(),
                GameUtils.isPlayerAliveAndSurvival(player), player.hasEffect(ModEffects.SHOP_BANNED),
                entries.getFirst().canDisplay(player), entries.getFirst().canBuy(player),
                shop.getPurchaseCooldownRemainingTicks(item));
        shop.tryBuy(0);
        var after = ledger.snapshot(player.getUUID());
        SRE.LOGGER.info("[pair] purchase delta={} cost={} balance={} ledger={} sales={} paid={}",
                player.getInventory().countItem(item) - items, shop.getTotalCost(), shop.balance,
                after.finalBalance, after.shopBuyCount, after.shopSpentCoins);
        check(player.getInventory().countItem(item) == items + 1 && shop.getTotalCost() == 50
                && shop.balance == openingBalance - 50 && shop.balance == after.finalBalance
                && after.shopBuyCount == 1 && after.shopSpentCoins == 50, "Purchase or ledger mismatch");
        Files.writeString(Path.of("purchase" + round), "doctor 1 50");
    }

    private static void check(boolean ok, String message) {
        if (!ok) throw new IllegalStateException(message);
    }
}
