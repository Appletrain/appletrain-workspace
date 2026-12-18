package io.wifi.starrailexpress.game;

import com.habitrain.core.game.sre.rest.EliminatedRestAreaService;
import com.habitrain.core.game.sre.role.sins.SevenSins;
import com.habitrain.core.game.sre.role.sins.component.LustRestrictionService;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.world.level.GameType;
import org.agmas.noellesroles.component.DeathPenaltyComponent;
import org.agmas.noellesroles.utils.RoleUtils;

import java.util.List;

final class RestrictionProbe {
    private static final String LUST = "habitrain_core:lust_identity_hidden";

    static void verify(GameTestHelper helper, List<TestPlayer> actors) {
        var level = helper.getLevel();
        var server = level.getServer();
        var game = SREGameWorldComponent.KEY.get(level);
        var first = actors.get(1);
        var second = actors.get(2);
        var victim = actors.get(3);
        var spawn = victim.position();
        RoleUtils.changeRole(first, SevenSins.LUST, false, false);
        RoleUtils.changeRole(second, SevenSins.LUST, false, false);
        helper.assertTrue(LustRestrictionService.isEffectiveLust(level, first)
                && LustRestrictionService.isEffectiveLust(level, second), "Missing restriction sources");
        victim.setGameMode(GameType.SPECTATOR);
        EliminatedRestAreaService.markEliminated(level, victim.getUUID());
        LustRestrictionService.onDeath(victim);
        var penalty = DeathPenaltyComponent.KEY.get(victim);
        long death = penalty.identityRestrictions.deathNumber(LUST);
        helper.assertTrue(death > 0 && penalty.hasPenalty(), "No restriction for the first death");
        penalty.setPenalty(900, false);
        penalty.init();
        helper.assertTrue(penalty.hasPenalty() && penalty.identityRestrictions.includes(LUST), "Timer cleared Lust");
        penalty.setPenaltyWithCameraLimit(900, first, false);
        LustRestrictionService.adminExempt(penalty);
        helper.assertTrue(penalty.hasPenalty() && !penalty.identityRestrictions.includes(LUST)
                && first.getUUID().equals(penalty.limitCameraUUID), "Exemption cleared the camera");
        penalty.init();
        helper.assertTrue(!penalty.hasPenalty(), "Identity still hidden after both releases");
        SRE.LOGGER.info("[acceptance] T18 both identity restriction release orders passed");

        victim.setCamera(second);
        victim.setCamera(victim);
        server.getCommands().performPrefixedCommand(victim.createCommandSourceStack(), "rest");
        helper.assertTrue(EliminatedRestAreaService.isResting(victim) && LustRestrictionService.isConfirmedDead(victim),
                "Entering rest revived the player");
        var cookie = CommonListenerCookie.createInitial(victim.getGameProfile(), false);
        ServerPlayConnectionEvents.DISCONNECT.invoker().onPlayDisconnect(victim.connection, server);
        victim.close();
        var rejoined = new TestPlayer(level, cookie);
        actors.set(3, rejoined);
        helper.assertTrue(rejoined.isSpectator() && LustRestrictionService.isConfirmedDead(rejoined),
                "Reconnecting after rest lost death state");
        LustRestrictionService.onPenaltyHandled(level, List.of(rejoined));
        var current = DeathPenaltyComponent.KEY.get(rejoined);
        helper.assertTrue(!current.identityRestrictions.includes(LUST), "Repeat judgment lost the exemption");
        GameUtils.revivePlayer(rejoined, spawn.x, spawn.y, spawn.z);
        helper.assertTrue(!LustRestrictionService.isConfirmedDead(rejoined), "Real revival failed");
        rejoined.setGameMode(GameType.SPECTATOR);
        LustRestrictionService.onDeath(rejoined);
        current = DeathPenaltyComponent.KEY.get(rejoined);
        helper.assertTrue(current.identityRestrictions.deathNumber(LUST) > death && current.hasPenalty(),
                "A new death inherited the exemption");
        SRE.LOGGER.info("[acceptance] T19 camera, rest, reconnect, repeat judgment, revival and second death passed");

        current.setPenalty(900, false);
        RoleUtils.changeRole(first, TMMRoles.CIVILIAN, false, false);
        helper.assertTrue(current.identityRestrictions.includes(LUST), "First departure cleared Lust");
        RoleUtils.changeRole(second, TMMRoles.CIVILIAN, false, false);
        helper.assertTrue(!current.identityRestrictions.includes(LUST) && current.hasPenalty(),
                "Last departure failed to release only Lust");
        current.init();
        helper.assertTrue(!current.hasPenalty(), "Unreleased penalty");
        GameUtils.revivePlayer(rejoined, spawn.x, spawn.y, spawn.z);
        helper.assertTrue(game.getRole(rejoined) == TMMRoles.CIVILIAN, "Lost role during reconnect");
        SRE.LOGGER.info("[acceptance] T20 two, one and zero Lust sources passed");
    }

}
