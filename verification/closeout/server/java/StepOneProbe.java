package io.wifi.starrailexpress.game;

import com.habitrain.core.api.role.v2.*;
import io.qihai.content.admin.AdminPanelActionHistory;
import io.qihai.content.admin.AdminPanelAuthSavedData;
import io.qihai.content.entity.TrainingDummyFakePlayer;
import io.qihai.register.QihaiRoles;
import io.qihai.role.lasthope.*;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.util.ShopEntry;
import java.nio.file.Files;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.storage.LevelResource;
import org.agmas.noellesroles.component.DeathPenaltyComponent;
import org.agmas.noellesroles.utils.RoleUtils;

final class StepOneProbe {
    static void verify(GameTestHelper helper, ServerPlayer player, ServerPlayer observer) {
        var server = helper.getLevel().getServer();
        var game = SREGameWorldComponent.KEY.get(player.level());
        var role = QihaiRoles.LAST_HOPE;
        var other = TMMRoles.CIVILIAN;
        var target = RoleKey.of(other.identifier());
        var api = RoleChangeApi.instance();
        game.addRole(player, role, false);
        var same = api.assign(player, RoleKey.of(role.identifier()), RoleChangeOptions.silent());
        helper.assertTrue(same.success(), "Same-role operation failed " + same);
        var wallet = SREPlayerShopComponent.KEY.get(player);
        int before = wallet.balance;
        var inventory = player.getInventory();
        inventory.setItem(0, Items.APPLE.getDefaultInstance());
        RoleUtils.changeRole(player, other, true, true, true);
        for (var result : java.util.List.of(api.assign(player, target, RoleChangeOptions.defaults()),
                api.transform(player, target, RoleChangeCause.CONVERSION), api.remove(player, RoleChangeCause.REMOVE))) {
            helper.assertTrue(!result.success() && "SAFETY_CHECK".equals(result.phase())
                    && result.message().contains("last_hope"), "Wrong denial " + result);
        }
        helper.assertTrue(game.getRole(player) == role && inventory.getItem(0).is(Items.APPLE)
                && before == wallet.balance, "Denied change mutated state");
        var name = player.getGameProfile().getName();
        var otherId = other.identifier().toString();
        helper.assertTrue(!AdminPanelActionHistory.applyChangeRole(observer, name, otherId), "Unprivileged change");
        var auth = AdminPanelAuthSavedData.get(server);
        auth.setAuthorized(observer.getUUID(), observer.getGameProfile().getName(), true);
        try {
            helper.assertTrue(AdminPanelActionHistory.applyChangeRole(observer, name, otherId)
                    && game.getRole(player) == other, "Authorized change failed");
        } finally {
            auth.setAuthorized(observer.getUUID(), observer.getGameProfile().getName(), false);
        }
        game.addRole(player, role, false);
        try {
            LastHopeRoleChangeGuard.runAllowed(() -> { throw new IllegalStateException("probe"); });
            helper.fail("Expected callback failure");
        } catch (IllegalStateException expected) {
            helper.assertTrue("probe".equals(expected.getMessage()), "Unexpected admin error");
        }
        RoleUtils.changeRole(player, other);
        helper.assertTrue(game.getRole(player) == role, "Authorization leaked");
        observer.setGameMode(GameType.SPECTATOR);
        LastHopeRedemptionHandler.start(player);
        helper.assertTrue(LastHopeSpectatorLockHandler.isLockedToLastHope(observer), "Missing camera lock");
        int paidBalance = wallet.balance;
        LastHopeShopPurchaseTracker.record(player, new ShopEntry(Items.APPLE.getDefaultInstance(), 5, ShopEntry.Type.TOOL), 5);
        LastHopeRedemptionHandler.cancel(player.getUUID(), server);
        LastHopeRedemptionHandler.cancel(player.getUUID(), server);
        helper.assertTrue(!DeathPenaltyComponent.hasPenalty(observer) && wallet.balance == paidBalance + 5,
                "Camera or refund not restored exactly once");
        observer.setGameMode(GameType.ADVENTURE);
        player.setGameMode(GameType.SPECTATOR);
        RoleUtils.changeRole(player, other, false, false);
        helper.assertTrue(game.getRole(player) == other, "Inactive role remained locked");
        player.setGameMode(GameType.ADVENTURE);
        var ordinary = api.transform(player, RoleKey.of(TMMRoles.KILLER.identifier()), RoleChangeCause.CONVERSION);
        helper.assertTrue(ordinary.success() && game.getRole(player) == TMMRoles.KILLER,
                "Ordinary conversion failed " + ordinary);
        SRE.LOGGER.info("[acceptance] Last Hope guard, admin, camera, refund passed");

        helper.assertTrue(TrainingDummyFakePlayer.spawnAt(player) != null, "Dummy spawn failed");
        var dummy = server.getPlayerList().getPlayers().stream().filter(TrainingDummyFakePlayer.class::isInstance)
                .map(TrainingDummyFakePlayer.class::cast).findFirst().orElseThrow();
        var file = server.getWorldPath(LevelResource.PLAYER_DATA_DIR).resolve(dummy.getUUID() + ".dat");
        server.getPlayerList().saveAll();
        dummy.removeDummy();
        helper.assertTrue(!Files.exists(file), "Training dummy persisted as a real player");
        SRE.LOGGER.info("[acceptance] training dummy save exclusion passed");
    }
}
