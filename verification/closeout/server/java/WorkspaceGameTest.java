package io.wifi.starrailexpress.game;

import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.SREConfig;
import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.role.RoleRuntime;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.SREAbilityPlayerComponent;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.contract.economy.EconomyEvents.LedgerCategory;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.contract.match.PlayerParticipation;
import io.wifi.starrailexpress.contract.match.RoundTime;
import com.habitrain.lottery.api.bridge.LotteryOperations;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.level.GameType;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.TreeMap;

/** Server-side registration, blocked skills and synthetic connections. No external clients. */
public final class WorkspaceGameTest implements FabricGameTest {
    private static final int[] SIZES = {2, 4, 8, 12, 20, 40};
    private static boolean active;

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 1200)
    public void rosterAndLoad(GameTestHelper helper) {
        var world = helper.getLevel();
        var game = SREGameWorldComponent.KEY.get(world);
        var profile = SREConfig.instance().balanceProfile;
        helper.assertTrue(profile.name().equals(System.getProperty("closeout.profile")), "Wrong profile " + profile);
        boolean production = profile == SREConfig.BalanceProfile.PRODUCTION_V5;
        helper.assertTrue((ProductionBalance.preset() != null) == production, "Unexpected production preset");
        var actors = new ArrayList<TestPlayer>();
        var mode = new SREMurderGameMode(SRE.id("acceptance"), 6000, 1);
        boolean available = game.isSkillAvailable;
        GameLifecycleEvents.ALLOW_GAME_END.register((level, winner, loose) -> !active);
        active = true;
        class Batch {
            void finish() {
                active = false;
                game.isSkillAvailable = available;
                if (game.isRunning()) GameUtils.finalizeGame(world);
                for (var player : actors) {
                    game.removeRole(player);
                    player.close();
                }
                actors.clear();
            }

            void populate(int n) {
                while (actors.size() < n) {
                    var actor = new TestPlayer(world, "Probe" + actors.size());
                    actors.add(actor);
                    actor.setGameMode(GameType.ADVENTURE);
                    game.addRole(actor, actors.size() % 4 == 1 ? TMMRoles.KILLER : TMMRoles.CIVILIAN, false);
                }
            }

            void verifyRoles() {
                var actor = actors.getFirst();
                helper.assertTrue(RoleRuntime.server() == world.getServer(), "Stale server in role API");
                helper.assertTrue(RoleRuntime.replay() == SRE.REPLAY_MANAGER, "Stale replay in role API");
                helper.assertTrue(RoundTime.ticks(1, 15) == 1500, "Incorrect round duration");
                var operations = LotteryOperations.current();
                var playerId = actor.getUUID();
                helper.assertTrue(operations.setCopies(playerId, "gun", "closeout", 2), "Cannot persist copies");
                helper.assertTrue(operations.adjustCopies(playerId, "revolver", "closeout", -1)
                        && operations.skinCopies(playerId, "gun", "closeout") == 1, "Skin copy alias mismatch");
                helper.assertTrue(operations.setCopies(playerId, "gun", "closeout", 0), "Cannot clear copies");
                int remaining = operations.remainingUses(actor);
                helper.assertTrue(remaining > 0 && operations.deductUses(actor, Integer.MAX_VALUE) == remaining
                        && operations.remainingUses(actor) == 0 && operations.deductUses(actor, 1) == 0,
                        "Daily card deduction exceeded the account quota");
                var wallet = SREPlayerShopComponent.KEY.get(actor);
                var ability = SREAbilityPlayerComponent.KEY.get(actor);
                var roles = new TreeMap<>(TMMRoles.ROLES);
                helper.assertTrue(roles.size() >= (production ? 260 : 258), "Incomplete roster " + roles.size());
                int checks = 0;
                for (var entry : roles.entrySet()) {
                    var role = entry.getValue();
                    String id = entry.getKey().toString();
                    helper.assertTrue(role.registeredNatively(), "Legacy registration " + id);
                    game.addRole(actor, role, false);
                    helper.assertTrue(game.getRole(actor) == role, "Assignment failed " + id);
                    ability.init(false);
                    var definitions = RoleSkill.getSelectableDefinitions(role);
                    int before = wallet.balance;
                    for (int slot = 0; slot < Math.max(1, definitions.size()); slot++) {
                        boolean cast = RoleSkill.beginUse(actor, actors.get(1).getUUID(), slot, RoleSkill.Phase.PRESS, false);
                        helper.assertTrue(!cast && wallet.balance == before, "Blocked action changed state " + id);
                        checks++;
                    }
                    var shop = ShopContent.getShopEntries(role.getIdentifier());
                    if (id.equals("western_cowboy:killer_duelist") || id.equals("western_cowboy:neutral_duelist")) {
                        helper.assertTrue(shop != null && shop.isEmpty(), "Unexpected duelist shop " + id);
                    }
                    SRE.LOGGER.info("[acceptance] role={} selectable={} shop={} kit={}", id,
                            definitions.size(), shop == null ? 0 : shop.size(), role.getDefaultItems().size());
                    game.removeRole(actor);
                    helper.assertTrue(game.getRole(actor) != role, "Removal failed " + id);
                }
                game.addRole(actor, TMMRoles.KILLER, false);
                wallet.initializeBalance(100);
                wallet.award(-7, LedgerCategory.ROLE_SKILL_COST);
                helper.assertTrue(wallet.balance == 93, "Unexpected balance after debit " + wallet.balance);
                wallet.replaceBalance(68, LedgerCategory.ADMIN_OR_REFUND);
                helper.assertTrue(wallet.balance == 68, "Unexpected replacement balance " + wallet.balance);
                SRE.LOGGER.info("[acceptance] profile={} roles={} blocked_checks={}", profile, roles.size(), checks);
            }

            void sample(int group, int tick, long[] times) {
                try {
                    if (tick == -3) populate(SIZES[group]);
                    if (tick < 0) {
                        helper.runAfterDelay(1, () -> sample(group, tick + 1, times));
                        return;
                    }
                    if (tick == 0) {
                        for (var actor : actors) actor.setGameMode(GameType.ADVENTURE);
                        var areas = AreasWorldComponent.KEY.get(world);
                        areas.setRoomCount(40);
                        GameUtils.setForcedReadyPlayers(actors.stream().map(TestPlayer::getUUID).toList());
                        GameUtils.trueStartGame(world, mode, 6000);
                        GameUtils.initializeGame(world);
                        areas.setPlayArea(actors.getFirst().getBoundingBox().inflate(100, 30, 100));
                        if (group == 0) {
                            game.isSkillAvailable = false;
                            verifyRoles();
                            StepOneProbe.verify(helper, actors.getFirst(), actors.get(1));
                            com.cheese.rolepack.role.OtakuProbe.verify(helper, actors.getFirst(), true);
                        }
                        game.isSkillAvailable = true;
                        for (int i = 0; i < actors.size(); i++) {
                            game.addRole(actors.get(i), i % 4 == 0 ? TMMRoles.KILLER : TMMRoles.CIVILIAN, false);
                        }
                    }
                    helper.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE,
                            "Round stopped at " + SIZES[group] + " tick " + tick);
                    helper.assertTrue(world.getServer().getPlayerList().getPlayerCount() == SIZES[group],
                            "Lost test player");
                    for (var actor : actors) {
                        helper.assertTrue(GameUtils.isPlayerAliveAndSurvival(actor), "Spectator at " + tick);
                        helper.assertTrue(PlayerParticipation.isActive(actor), "Public participation rule at " + tick);
                        actor.channel.runPendingTasks();
                        Object message;
                        while ((message = actor.channel.readOutbound()) != null) {
                            io.netty.util.ReferenceCountUtil.release(message);
                        }
                    }
                    if (tick >= 10) {
                        long[] ticks = world.getServer().getTickTimesNanos();
                        times[tick - 10] = ticks[Math.floorMod(world.getServer().getTickCount() - 1, ticks.length)];
                    }
                    if (tick < 109) {
                        helper.runAfterDelay(1, () -> sample(group, tick + 1, times));
                        return;
                    }
                    Arrays.sort(times);
                    helper.assertTrue(times[0] > 0, "Missing tick sample");
                    SRE.LOGGER.info("[acceptance] synthetic={} n={} p50_us={} p95_us={} max_us={}",
                            SIZES[group], times.length, times[49] / 1000, times[94] / 1000, times[99] / 1000);
                    GameUtils.finalizeGame(world);
                    helper.assertTrue(!game.isRunning(), "Round failed to settle");
                    if (group + 1 < SIZES.length) {
                        helper.runAfterDelay(1, () -> sample(group + 1, -3, times));
                        return;
                    }
                } catch (RuntimeException | Error error) {
                    finish();
                    throw error;
                }
                finish();
                helper.succeed();
            }
        }
        new Batch().sample(0, -3, new long[100]);
    }
}
