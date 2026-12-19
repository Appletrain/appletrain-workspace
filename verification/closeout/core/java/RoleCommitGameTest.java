package io.wifi.starrailexpress.game;

import com.habitrain.core.api.role.v3.*;
import com.habitrain.core.role.change.RoleChangeServiceImpl;
import com.habitrain.core.role.change.RoleChangeTransaction.Stage;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.api.registry.RoleActionContext.RoleChangeOutcome;
import io.wifi.starrailexpress.api.registry.RoleRequestProbe;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.cca.SRERoleWorldComponent;
import io.wifi.starrailexpress.event.RoleChangeGuard;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import io.wifi.starrailexpress.stats.PlayerStatsManager;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.GameType;
import org.agmas.harpymodloader.events.ModdedRoleAssigned;
import org.agmas.harpymodloader.events.ModdedRoleRemoved;

/** Only the two upstream mods, their external libraries and a test entrypoint are loaded. */
public final class RoleCommitGameTest implements FabricGameTest {
    private static final class Probe {
        int guards, removed, assigned;
        boolean reject = true;
    }

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 200)
    public void roleWrites(GameTestHelper helper) {
        RegistrationProbe.verify(helper);
        RoleContentProbe.verify(helper);
        var world = helper.getLevel();
        var game = SREGameWorldComponent.KEY.get(world);
        var roles = SRERoleWorldComponent.KEY.get(world);
        var service = (RoleChangeServiceImpl) RoleChangeApi.instance();
        var civilian = RoleKey.of(TMMRoles.CIVILIAN.identifier());
        var killer = RoleKey.of(TMMRoles.KILLER.identifier());
        try (var player = new TestPlayer(world, "commit_actor"); var viewer = new TestPlayer(world, "commit_viewer")) {
            player.setGameMode(GameType.ADVENTURE);
            viewer.setGameMode(GameType.ADVENTURE);
            game.addRole(player, TMMRoles.CIVILIAN, false);
            game.addRole(viewer, TMMRoles.VIGILANTE, false);
            game.setGameStatus(SREGameWorldComponent.GameStatus.ACTIVE);
            var id = player.getUUID();
            var probe = new Probe();
            RoleChangeGuard.BEFORE_CHANGE.register(request -> {
                if (request.player() != player) return null;
                probe.guards++;
                return probe.reject ? "deliberate veto" : null;
            });
            ModdedRoleAssigned.EVENT.register((who, role) -> { if (who == player) probe.assigned++; });
            ModdedRoleRemoved.EVENT.register((who, role) -> { if (who == player) probe.removed++; });
            var stats = PlayerStatsManager.get(player);
            var kills = stats.getOrCreateRoleStats(killer.location());
            var civilians = stats.getOrCreateRoleStats(civilian.location());
            int previous = kills.getTimesPlayed(), ordinary = civilians.getTimesPlayed();
            int history = service.recordedTimeline(id).size();
            long initial = roles.assignmentSequence(id);
            var shop = SREPlayerShopComponent.KEY.get(player);
            int balance = shop.balance;
            player.getInventory().setItem(0, Items.APPLE.getDefaultInstance());
            helper.assertTrue(RoleRequestProbe.request(player, TMMRoles.CIVILIAN) == RoleChangeOutcome.VETOED_BY_TARGET_POLICY
                    && RoleRequestProbe.request(player, TMMRoles.KILLER) == RoleChangeOutcome.VETOED_BY_TARGET_POLICY,
                    "Veto of a native change reported success");
            helper.assertTrue(!service.assign(player, killer, RoleChangeOptions.defaults()).success()
                    && !service.remove(player, RoleChangeCause.REMOVE).success()
                    && !service.transform(player, killer, RoleChangeCause.CONVERSION).success()
                    && probe.guards == 5 && initial == roles.assignmentSequence(id)
                    && player.getInventory().getItem(0).is(Items.APPLE) && balance == shop.balance, "Veto changed player");
            probe.reject = false;
            helper.assertTrue(service.assign(player, civilian, RoleChangeOptions.defaults()).success()
                    && initial == roles.assignmentSequence(id), "Same role was not a no-op");
            for (var stage : java.util.List.of(Stage.UPDATE_MODE, Stage.INIT_NEW, Stage.COMMIT_OLD,
                    Stage.WRITE_HISTORY, Stage.AFTER_ASSIGNED, Stage.SYNC_CLIENT)) {
                helper.assertTrue(roles.visibility().grant(viewer, player, 100), "Inspection denied");
                service.setFaultInjector(at -> at == stage ? new IllegalStateException("probe " + stage) : null);
                var result = service.transform(player, killer, RoleChangeCause.CONVERSION);
                helper.assertTrue(!result.success() && stage.name().equals(result.phase())
                        && game.getRole(player) == TMMRoles.CIVILIAN && !roles.visibility().snapshot(viewer).inspected().contains(id),
                        "Bad rollback " + result);
            }
            helper.assertTrue(!service.remove(player, RoleChangeCause.REMOVE).success()
                    && game.getRole(player) == TMMRoles.CIVILIAN, "Removal rollback lost previous role");
            helper.assertTrue(!service.assign(player, civilian, RoleChangeOptions.forceReinitialize()).success()
                    && probe.removed == 0 && probe.assigned == 0 && service.recordedTimeline(id).size() == history
                    && previous == kills.getTimesPlayed() && ordinary == civilians.getTimesPlayed()
                    && shop.balance == balance, "Failed change published effects");
            service.setFaultInjector(null);
            helper.assertTrue(RoleRequestProbe.request(player, TMMRoles.KILLER) == RoleChangeOutcome.APPLIED
                    && probe.removed == 1 && probe.assigned == 1 && kills.getTimesPlayed() == previous + 1,
                    "Native success did not publish exactly once");
            var result = service.transform(player, civilian, RoleChangeCause.CONVERSION);
            helper.assertTrue(result.success() && game.getRole(player) == TMMRoles.CIVILIAN
                    && probe.removed == 2 && probe.assigned == 2 && civilians.getTimesPlayed() == ordinary + 1
                    && service.recordedTimeline(id).size() == history + 1, "Managed change " + result);
            long before = roles.assignmentSequence(id);
            helper.assertTrue(roles.visibility().grant(viewer, player, 100)
                    && service.assign(player, civilian, RoleChangeOptions.forceReinitialize()).success()
                    && roles.assignmentSequence(id) > before && !roles.visibility().snapshot(viewer).inspected().contains(id)
                    && probe.removed == 3 && probe.assigned == 3 && civilians.getTimesPlayed() == ordinary + 2,
                    "Managed reinitialization");
            helper.assertTrue(roles.visibility().grant(viewer, player, 100)
                    && service.remove(player, RoleChangeCause.REMOVE).success() && game.getRole(player) == null
                    && probe.removed == 4 && probe.assigned == 3 && roles.assignmentSequence(id) == 0,
                    "Managed removal");
            service.setFaultInjector(at -> at == Stage.INIT_NEW ? new IllegalStateException("first assignment") : null);
            helper.assertTrue(!service.assign(player, killer, RoleChangeOptions.defaults()).success()
                    && game.getRole(player) == null && roles.assignmentSequence(id) == 0, "First assignment not rolled back");
            service.setFaultInjector(null);
            helper.assertTrue(service.assign(player, civilian, RoleChangeOptions.silent()).success()
                    && probe.removed == 4 && probe.assigned == 4 && civilians.getTimesPlayed() == ordinary + 2
                    && !roles.visibility().snapshot(viewer).inspected().contains(id)
                    && service.recordedTimeline(id).size() == history + 3, "Silent assignment or stale inspection");
            SRE.LOGGER.info("[acceptance] native and managed role commits passed");
        } finally {
            service.setFaultInjector(null);
            game.clearRoleMap(false);
            game.setGameStatus(SREGameWorldComponent.GameStatus.INACTIVE);
        }
        helper.succeed();
    }
}
