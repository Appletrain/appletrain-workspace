package com.cheese.rolepack.role;

import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.TMMRoles;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.Items;
import org.agmas.harpymodloader.component.WorldModifierComponent;
import org.agmas.harpymodloader.modifiers.HMLModifiers;
import org.agmas.noellesroles.utils.RoleUtils;

public final class OtakuProbe {
    public static void verify(GameTestHelper helper, ServerPlayer player, boolean cowboy) {
        helper.assertTrue(FabricLoader.getInstance().isModLoaded("western_cowboy") == cowboy, "Wrong cowboy setup");
        var id = ResourceLocation.parse("western_cowboy:gigantism");
        var giant = HMLModifiers.getModifier(id);
        helper.assertTrue((giant != null) == cowboy, "Gigantism registration mismatch");
        helper.assertTrue(HMLModifiers.MODIFIERS.stream().filter(m -> id.equals(m.identifier())).count()
                == (cowboy ? 1 : 0), "Duplicate gigantism registration");
        var world = WorldModifierComponent.getInstance(player.level());
        var uuid = player.getUUID();
        var role = OtakuRole.role();
        helper.assertTrue(role != null, "Missing Otaku role");
        // The live round may already have assigned RANDOM. removeModifier releases only LEGACY.
        // Establish the fixture once, so leaks between the two ownership cases still fail.
        if (cowboy) world.clearModifier(uuid, giant);
        for (boolean existing : cowboy ? new boolean[]{true, false} : new boolean[]{false}) {
            if (existing) world.addModifier(uuid, giant);
            if (cowboy) helper.assertTrue(world.isModifier(player, giant) == existing, "Wrong initial giant ownership");
            RoleUtils.changeRole(player, role, false, false);
            var data = OtakuRole.dataOf(player);
            helper.assertTrue(data != null, "No Otaku data");
            OtakuRole.tickPlayer(player, data);
            if (cowboy) helper.assertTrue(world.isModifier(player, giant), "Missing giant");
            for (int i = 0; i < 2; i++) role.onFinishQuest(player, "exercise");
            OtakuRole.tickPlayer(player, data);
            OtakuRole.tickPlayer(player, data);
            if (cowboy) helper.assertTrue(world.isModifier(player, giant) == existing, "Incorrect giant ownership");
            for (int i = 0; i < 3; i++) role.onFinishQuest(player, "eat");
            helper.assertTrue(OtakuRole.canStartRoll(player, data), "Food tasks did not unlock roll");
            player.getInventory().setItem(0, Items.APPLE.getDefaultInstance());
            OtakuRole.startRoll(player, data);
            OtakuRole.tickPlayer(player, data);
            helper.assertTrue(data.getRollTicks() == OtakuRole.ROLL_DURATION_TICKS - 1, "Roll did not advance");
            helper.assertTrue(data.isRolling() && player.getCooldowns().isOnCooldown(Items.APPLE), "Roll lock missing");
            RoleUtils.changeRole(player, TMMRoles.CIVILIAN, false, false);
            helper.assertTrue(!data.isRolling() && !player.getCooldowns().isOnCooldown(Items.APPLE)
                    && player.getDeltaMovement().lengthSqr() == 0, "Roll cleanup failed");
            if (cowboy) helper.assertTrue(world.isModifier(player, giant) == existing, "Role loss removed foreign grant");
            if (existing) world.removeModifier(uuid, giant);
        }
        if (cowboy) {
            RoleUtils.changeRole(player, role, false, false);
            var data = OtakuRole.dataOf(player);
            OtakuRole.tickPlayer(player, data);
            helper.assertTrue(world.isModifier(player, giant), "No isolated role grant");
            RoleUtils.changeRole(player, TMMRoles.CIVILIAN, false, false);
            helper.assertTrue(!world.isModifier(player, giant), "Role loss kept role grant before exercise");
        }
        SRE.LOGGER.info("[acceptance] Otaku tasks, roll and cleanup passed cowboy={}", cowboy);
    }
}
