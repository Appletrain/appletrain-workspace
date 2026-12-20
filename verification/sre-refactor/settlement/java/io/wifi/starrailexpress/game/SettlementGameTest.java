package io.wifi.starrailexpress.game;

import com.habitrain.core.api.match.MatchEvents;
import com.habitrain.core.api.match.MatchSettlement;
import com.habitrain.core.api.match.MatchWinKind;
import com.habitrain.lottery.api.daily.HabiDailyTaskApi;
import com.habitrain.lottery.api.player.HabiLotteryApi;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.SREGameRoundEndComponent;
import io.wifi.starrailexpress.cca.SREGameTimeComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent.GameStatus;
import io.wifi.starrailexpress.contract.economy.EconomyEvents;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.contract.record.MatchRecordStorageSpi;
import io.wifi.starrailexpress.event.OnGameEnd;
import io.wifi.starrailexpress.event.OnPlayerDeathWithKiller;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import io.wifi.starrailexpress.progression.ProgressionDataManager;
import io.wifi.starrailexpress.stats.PlayerStatsManager;
import net.exmo.sre.record.MatchRecordStore;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

/** One test, one fresh server world. Observe the actual providers without replacing any of them. */
public final class SettlementGameTest implements FabricGameTest {
    private static final ResourceLocation TASK = ResourceLocation.parse("habitrain_lottery:play_matches");

    private static final class Trace {
        final List<String> order = new ArrayList<>();
        final List<MatchSettlement> core = new ArrayList<>();
        final List<String> saves = new ArrayList<>();
        final List<UUID> claims = new ArrayList<>();
        final Map<UUID, Boolean> outcomes = new HashMap<>();
        int bounty;

        void listen(ServerPlayer victim, ServerPlayer killer) {
            OnPlayerDeathWithKiller.EVENT.register((target, source, reason) -> {
                order.add(target == victim && source == killer && GameConstants.DeathReasons.KNIFE.equals(reason)
                        ? "death" : "unexpected-death");
            });
            EconomyEvents.BALANCE_COMMITTED.register((context, applied, balance) -> {
                if (context.category() == EconomyEvents.LedgerCategory.KILL_BOUNTY) {
                    order.add(context.player() == killer ? "bounty" : "wrong-payee");
                    bounty += applied;
                }
            });
            GameLifecycleEvents.ALLOW_STOP.register((world, key) -> {
                order.add("allow");
                return true;
            });
            GameLifecycleEvents.BEFORE_STOP.register(world -> order.add("before"));
            GameLifecycleEvents.FINALIZE_ROUND.register((world, scope) -> {
                order.add("finalize");
                scope.onFinish(ok -> order.add(ok ? "complete" : "aborted"));
                return true;
            });
            OnGameEnd.EVENT.register((world, game) -> order.add("end"));
            MatchEvents.ROUND_ENDED.register((world, settlement) -> {
                order.add("core");
                core.add(settlement);
            });
            GameLifecycleEvents.AFTER_WIN_STATS.register(world -> order.add("stats"));
            ProgressionDataManager.ROUND_SETTLED.register((player, role, won) -> {
                order.add("settled");
                outcomes.put(player.getUUID(), won);
            });
            MatchRecordStorageSpi.BEFORE_STORE.register((world, id) -> {
                order.add("store");
                saves.add(id);
                return id;
            });
            HabiDailyTaskApi.addClaimListener((player, task) -> {
                if (TASK.equals(task)) claims.add(player.getUUID());
            });
        }
    }

    @GameTest(template = EMPTY_STRUCTURE)
    public void killAndTimeoutOnSameTick(GameTestHelper helper) {
        var world = helper.getLevel();
        var game = SREGameWorldComponent.KEY.get(world);
        var previous = game.gameMode;
        var victim = new LifecycleGameTest.TestPlayer(world, "c04_passenger");
        var killer = new LifecycleGameTest.TestPlayer(world, "c04_killer");
        boolean deferred = false;
        try {
            helper.assertTrue(Boolean.getBoolean("sre.testLotteryRecords") && MatchRecordStore.isAvailable(),
                    "Load lottery.init.gradle before settlement.init.gradle");
            var trace = new Trace();
            trace.listen(victim, killer);
            // Only this isolated board enables the three-match task. No synthetic settlement or claim.
            helper.assertTrue(HabiDailyTaskApi.progress(victim, TASK) == 0
                    && HabiDailyTaskApi.progress(killer, TASK) == 0
                    && HabiDailyTaskApi.advance(victim, TASK, 2)
                    && HabiDailyTaskApi.progress(victim, TASK) == 2
                    && !HabiDailyTaskApi.claim(victim, TASK), "Missing isolated board or premature claim");
            int victimBalance = HabiLotteryApi.getGreenApples(victim);
            int killerBalance = HabiLotteryApi.getGreenApples(killer);
            int wins = PlayerStatsManager.get(victim).getTotalWins();
            int losses = PlayerStatsManager.get(killer).getTotalLosses();
            var mode = new SREMurderGameMode(SRE.id("c04_settlement"), 100, 2) {
                // This fixture begins at the end of a round. Retain the ordinary non-forced knife path.
                @Override public boolean hasSafeTime() { return false; }
                @Override public void beforeInitializeGame(ServerLevel w, SREGameWorldComponent g, List<ServerPlayer> p) {}
                @Override public void initializeGame(ServerLevel w, SREGameWorldComponent g, List<ServerPlayer> p) {
                    g.addRole(victim, TMMRoles.CIVILIAN, false);
                    g.addRole(killer, TMMRoles.KILLER, false);
                }
            };
            GameUtils.setForcedReadyPlayers(List.of(victim.getUUID(), killer.getUUID()));
            GameUtils.trueStartGame(world, mode, 100);
            GameUtils.initializeGame(world);
            UUID request = GameLifecycleManager.currentRequest(world);
            helper.assertTrue(request != null && game.getGameStatus() == GameStatus.ACTIVE, "Start refused");
            long tick = world.getGameTime();
            GameUtils.killPlayer(victim, false, killer, GameConstants.DeathReasons.KNIFE);
            var death = GameUtils.getPlayerLastDeathInfo(victim);
            helper.assertTrue(death != null && death.dead() && death.time() == tick
                    && killer.getUUID().equals(death.killer()) && GameUtils.isPlayerEliminated(victim)
                    && !GameUtils.isPlayerEliminated(killer), "No confirmed elimination " + trace.order);
            // The normal knife path can add time. Expire the clock after the kill and before the same tick's check.
            SREGameTimeComponent.KEY.get(world).setTime(0);
            mode.tickServerGameLoop(world, game);
            var round = SREGameRoundEndComponent.KEY.get(world);
            helper.assertTrue(world.getGameTime() == tick && game.getGameStatus() == GameStatus.STOPPING
                    && round.getWinStatus() == GameUtils.WinStatus.TIME, "Timeout lost " + round.getWinStatus());
            GameUtils.stopGame(world);
            GameUtils.finalizeGame(world);
            GameUtils.finalizeGame(world);
            var expected = Map.of(victim.getUUID(), true, killer.getUUID(), false);
            helper.assertTrue(game.getGameStatus() == GameStatus.INACTIVE && GameLifecycleManager.current() == null
                    && game.getRoles().isEmpty(), "Session leaked");
            helper.assertTrue(trace.order.equals(List.of("death", "bounty", "allow", "before", "finalize", "end",
                    "core", "stats", "settled", "settled", "store", "complete")) && trace.bounty > 0,
                    "Unexpected settlement order " + trace.order + " bounty=" + trace.bounty);
            var core = trace.core.getFirst();
            helper.assertTrue(!core.matchKey().isBlank() && core.winKind() == MatchWinKind.INNOCENT
                    && core.participants().equals(expected.keySet()) && core.winners().equals(Set.of(victim.getUUID()))
                    && trace.outcomes.equals(expected) && PlayerStatsManager.get(victim).getTotalWins() == wins + 1
                    && PlayerStatsManager.get(killer).getTotalLosses() == losses + 1, "Core or player settlement mismatch");
            var replay = SRE.REPLAY_MANAGER.loadReplay();
            helper.assertTrue(replay != null && replay.getPlayerResults().equals(expected), "Replay results mismatch");
            var page = MatchRecordStore.listWindowAsync(0, 10).orTimeout(5, TimeUnit.SECONDS).join();
            helper.assertTrue(page.items().size() == 1 && page.items().getFirst().matchId.equals(trace.saves.getFirst()),
                    "Expected exactly one new indexed record " + trace.saves);
            var record = MatchRecordStore.loadAsync(trace.saves.getFirst()).orTimeout(5, TimeUnit.SECONDS)
                    .join().orElseThrow();
            helper.assertTrue(record.matchId.equals(trace.saves.getFirst()) && "TIME".equals(record.winningTeam)
                    && record.events.stream().filter(e -> "PLAYER_KILL".equals(e.type)).count() == 1
                    && record.players.size() == 2 && record.players.stream().allMatch(p -> {
                        var id = UUID.fromString(p.uuid);
                        return expected.containsKey(id) && expected.get(id).equals(p.won) && p.alive == id.equals(killer.getUUID());
                    }), "Lottery record did not retain the death and winners " + record.toJson());
            // Lottery consumes the progression snapshot on END_SERVER_TICK. Both players must remain online.
            helper.runAfterDelay(4, () -> {
                try (victim; killer) {
                    int a = HabiDailyTaskApi.progress(victim, TASK);
                    int b = HabiDailyTaskApi.progress(killer, TASK);
                    helper.assertTrue(a == 3 && b == 1 && trace.claims.isEmpty()
                            && HabiLotteryApi.getGreenApples(victim) == victimBalance,
                            "Daily task increment mismatch " + a + "/" + b);
                    helper.assertTrue(!HabiDailyTaskApi.claim(killer, TASK) && HabiDailyTaskApi.claim(victim, TASK)
                            && !HabiDailyTaskApi.claim(victim, TASK) && HabiDailyTaskApi.claimed(victim, TASK)
                            && !HabiDailyTaskApi.claimed(killer, TASK) && trace.claims.equals(List.of(victim.getUUID()))
                            && HabiLotteryApi.getGreenApples(victim) == victimBalance + 60
                            && HabiLotteryApi.getGreenApples(killer) == killerBalance, "Daily claim was lost or repeated");
                    SRE.LOGGER.info("[c04] tick={} request={} core={} match={} victim={} killer={} bounty={} progress=3,1 "
                                    + "claimed=1 apples=60 events={}", tick, request, core.matchKey(), record.matchId,
                            victim.getUUID(), killer.getUUID(), trace.bounty, trace.order);
                } finally {
                    game.gameMode = previous;
                }
                helper.succeed();
            });
            deferred = true;
        } finally {
            GameUtils.clearForcedReadyPlayers();
            if (!deferred) {
                try (victim; killer) {
                    if (game.getGameStatus() != GameStatus.INACTIVE) GameUtils.finalizeGame(world);
                } finally {
                    game.gameMode = previous;
                }
            }
        }
    }
}
