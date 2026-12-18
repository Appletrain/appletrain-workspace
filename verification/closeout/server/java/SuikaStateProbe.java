package com.bjs.rolepack.role;

import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.Items;

import java.util.UUID;

/** Seed a partly spent burst without killing a participant in the load test. */
public final class SuikaStateProbe {
    public static void seed(GameTestHelper helper, ServerPlayer player, UUID target) {
        var state = SuikaState.peek(player);
        helper.assertTrue(state != null && state.burst == 0 && state.damaged.isEmpty(), "Old burst or hits");
        state.damaged.add(target);
        state.burst = 2;
        state.indicate(player, Items.COMMAND_BLOCK, 40);
    }

    public static void restored(GameTestHelper helper, ServerPlayer player) {
        var state = SuikaState.peek(player);
        helper.assertTrue(state != null && state.form == SuikaState.Form.NORMAL && state.burst == 0
                && state.damaged.isEmpty(), "Pill retained hit or burst state");
    }

    public static void released(GameTestHelper helper, ServerPlayer player) {
        helper.assertTrue(SuikaState.peek(player) == null, "Suika slot survived exit");
        helper.assertTrue(!BingSuikaRole.isBigScale(player) && !BingSuikaRole.isSmallScale(player), "Form survived exit");
        helper.assertTrue(!player.getCooldowns().isOnCooldown(Items.COMMAND_BLOCK), "Push cooldown survived exit "
                + player.getCooldowns().getCooldownPercent(Items.COMMAND_BLOCK, 0) + " at " + player.tickCount);
    }
}
