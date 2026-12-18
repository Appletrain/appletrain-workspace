package com.cheese.rolepack.role;

import io.qihai.content.admin.AdminPanelActionHistory;
import io.qihai.content.admin.AdminPanelAuthSavedData;
import io.qihai.role.PlayerModifierClear;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.TMMRoles;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import org.agmas.harpymodloader.component.WorldModifierComponent;
import org.agmas.harpymodloader.modifiers.HMLModifiers;
import org.agmas.noellesroles.utils.RoleUtils;

public final class GigantismProbe {
    public static void verify(GameTestHelper helper, ServerPlayer player, ServerPlayer admin) {
        var world = WorldModifierComponent.getInstance(player.level());
        var id = ResourceLocation.parse("western_cowboy:gigantism");
        var giant = HMLModifiers.getModifier(id);
        var uuid = player.getUUID();
        var role = OtakuRole.role();
        var auth = AdminPanelAuthSavedData.get(player.server);
        auth.setAuthorized(admin.getUUID(), admin.getGameProfile().getName(), true);
        try {
            RoleUtils.changeRole(player, role, false, false);
            var data = OtakuRole.dataOf(player);
            OtakuRole.tickPlayer(player, data);
            helper.assertTrue(world.isModifier(player, giant), "Missing initial role grant");
            helper.assertTrue(AdminPanelActionHistory.applyGiveModifier(admin, player.getGameProfile().getName(),
                    id.toString()), "Admin grant failed");
            role.onFinishQuest(player, "exercise");
            role.onFinishQuest(player, "exercise");
            OtakuRole.tickPlayer(player, data);
            helper.assertTrue(world.isModifier(player, giant), "Exercise removed the later admin grant");
            AdminPanelActionHistory.undo(admin);
            helper.assertTrue(!world.isModifier(player, giant), "Undo kept a redundant admin grant");
            RoleUtils.changeRole(player, TMMRoles.CIVILIAN, false, false);
            SRE.LOGGER.info("[acceptance] T16 role -> admin -> exercise -> undo passed");
        } finally {
            auth.setAuthorized(admin.getUUID(), admin.getGameProfile().getName(), false);
        }
        world.addModifier(uuid, giant);
        RoleUtils.changeRole(player, role, false, false);
        var data = OtakuRole.dataOf(player);
        for (int i = 0; i < 205; i++) OtakuRole.tickPlayer(player, data);
        world.removeModifier(uuid, giant);
        helper.assertTrue(world.isModifier(player, giant), "External release removed the role grant");
        RoleUtils.changeRole(player, TMMRoles.CIVILIAN, false, false);
        helper.assertTrue(!world.isModifier(player, giant), "Repeated claims leaked a role grant");
        world.addModifier(uuid, giant);
        world.setAdminModifier(uuid, giant, true);
        PlayerModifierClear.clearAll(player);
        helper.assertTrue(!world.isModifier(player, giant), "Explicit clear kept a grant");
    }
}
