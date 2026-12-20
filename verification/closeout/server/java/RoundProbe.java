package io.wifi.starrailexpress.game;

import com.habitrain.core.api.match.MatchAssignment;
import com.habitrain.core.api.match.MatchEvents;
import com.habitrain.core.api.match.MatchRoundId;
import com.habitrain.core.api.match.MatchStage;
import com.habitrain.core.api.match.MatchStateApi;
import com.habitrain.core.game.sre.match.ServerMatchContext;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import org.agmas.noellesroles.utils.RoleUtils;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;

/** Exercise the real two consecutive rounds of WorkspaceGameTest on the same map. */
final class RoundProbe {
    private final GameTestHelper helper;
    private final ServerLevel level;
    private final AtomicInteger accepted = new AtomicInteger();
    private final AtomicInteger stale = new AtomicInteger();
    private MatchRoundId current;
    private MatchRoundId settled;
    private MatchAssignment first;
    private int number;

    RoundProbe(GameTestHelper helper) {
        this.helper = helper;
        level = helper.getLevel();
        MatchEvents.ROUND_ENDED.register((world, result) -> {
            if (world == level && MatchStateApi.stage(world) == MatchStage.SETTLING) {
                settled = MatchStateApi.round(world).orElse(null);
                if (first != null) first.executeIfRunning(world.getServer(), p -> stale.incrementAndGet());
            }
        });
    }

    void prepare() {
        var gate = ServerMatchContext.GATE;
        String dim = ServerMatchContext.dimension(level);
        helper.assertTrue(MatchStateApi.round(level).isEmpty(), "Lobby exposes a previous match");
        if (number == 0) {
            helper.assertTrue(gate.vote(dim), "First vote refused");
            var aborted = gate.snapshot();
            gate.releaseVote(aborted);
            helper.assertTrue(gate.vote(dim), "New vote refused");
            var replacement = MatchStateApi.round(level).orElseThrow();
            gate.releaseVote(aborted);
            helper.assertTrue(MatchStateApi.round(level).orElseThrow().equals(replacement), "Stale vote released replacement");
            gate.reset();
            helper.assertTrue(gate.vote(dim), "Vote after reset refused");
            helper.assertTrue(!MatchStateApi.round(level).orElseThrow().serverId().equals(replacement.serverId()),
                    "Restart retained server identity");
            SRE.LOGGER.info("[acceptance] T15 stale vote cancellation and server identity reset passed");
        } else helper.assertTrue(gate.vote(dim), "Second round refused");
        number++;
        var vote = MatchStateApi.round(level).orElseThrow();
        helper.assertTrue(!vote.equals(current) && MatchStateApi.stage(level) == MatchStage.VOTING, "Reused vote identity");
        helper.assertTrue(gate.load(dim) && MatchStateApi.stage(level) == MatchStage.LOADING
                && MatchStateApi.round(level).orElseThrow().equals(vote), "Loading changed the round");
        // The vote adapter owns the hand-off. A direct native confirmation cannot take LOADING.
        helper.assertTrue(gate.start(dim) && MatchStateApi.stage(level) == MatchStage.STARTING
                && MatchStateApi.round(level).orElseThrow().equals(vote), "Vote hand-off changed the round");
        current = vote;
    }

    void running(ServerPlayer player) {
        var server = level.getServer();
        var game = SREGameWorldComponent.KEY.get(level);
        helper.assertTrue(MatchStateApi.stage(level) == MatchStage.RUNNING
                && current.equals(MatchStateApi.round(level).orElseThrow()), "Running round changed");
        var original = game.getRole(player);
        var before = MatchStateApi.assignment(player).orElseThrow();
        RoleUtils.changeRole(player, TMMRoles.CIVILIAN, false, false);
        RoleUtils.changeRole(player, original, false, false);
        var after = MatchStateApi.assignment(player).orElseThrow();
        helper.assertTrue(game.getRole(player) == original && after.sequence() != before.sequence(), "A-B-A reused assignment");
        if (first == null) first = after;
        CompletableFuture.runAsync(() -> {
            before.executeIfRunning(server, p -> stale.incrementAndGet());
            if (number == 2) first.executeIfRunning(server, p -> stale.incrementAndGet());
            after.executeIfRunning(server, p -> {
                if (server.isSameThread() && p == player) accepted.incrementAndGet();
            });
        }).join();
    }

    void checkAsync() {
        helper.assertTrue(accepted.get() == number && stale.get() == 0, "Wrong callback execution count");
        if (number == 2) SRE.LOGGER.info("[acceptance] T14 server thread, cross-round and A-B-A callbacks passed");
    }

    void afterSettlement() {
        helper.assertTrue(current.equals(settled) && MatchStateApi.round(level).isEmpty()
                && MatchStateApi.stage(level) == MatchStage.LOBBY && stale.get() == 0, "Incorrect settlement or lobby identity");
        if (number == 2) SRE.LOGGER.info("[acceptance] T13 voting, loading, running, settling and lobby passed twice");
    }
}
