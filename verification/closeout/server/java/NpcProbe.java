package io.wifi.starrailexpress.game;

import com.kghua.npcai.NpcAiMod;
import com.kghua.npcai.data.NpcAdminStorage;
import com.kghua.npcai.network.OpenNpcAdminPacket;
import com.kghua.npcai.network.OpenNpcChatPacket;
import com.kghua.npcai.service.NpcPanelService;
import com.kghua.npcai.webbridge.WebBridge;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.network.protocol.common.ClientboundCustomPayloadPacket;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.item.ItemStack;

final class NpcProbe {
    static boolean disconnect(GameTestHelper helper) {
        if (!Boolean.getBoolean("closeout.loopback")) return true;
        if (!WebBridge.isReady()) return false;
        var config = com.kghua.npcai.server.config.ConfigFileManager.root();
        helper.assertTrue(config.get("closeout").getAsString().equals("legacy")
                && config.get("_template_version").getAsInt() > 0, "Lost legacy config");
        WebBridge.forceReconnect();
        helper.assertTrue(!WebBridge.isReady(), "Old website session still active");
        return true;
    }

    private static long packets(TestPlayer player, Class<?> type) {
        player.channel.runPendingTasks();
        player.channel.flushOutbound();
        return player.channel.outboundMessages().stream().filter(packet ->
                packet instanceof ClientboundCustomPayloadPacket custom && type.isInstance(custom.payload())).count();
    }

    static void verify(GameTestHelper helper, TestPlayer admin, TestPlayer player) {
        var level = helper.getLevel();
        var pos = player.blockPosition().above(2);
        var previous = level.getBlockState(pos);
        var firstHand = admin.getMainHandItem();
        var secondHand = player.getMainHandItem();
        NpcAdminStorage.addAdmin(admin.getUUID());
        try {
            level.setBlockAndUpdate(pos, NpcAiMod.NPC_MODEL_BLOCK.defaultBlockState());
            player.setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(NpcAiMod.NPC_ADMIN_TOOL));
            admin.setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(NpcAiMod.NPC_ADMIN_TOOL));
            NpcPanelService.dispatch(player, pos);
            NpcPanelService.dispatch(admin, pos);
            helper.assertTrue(packets(player, OpenNpcAdminPacket.class) == 0
                    && packets(admin, OpenNpcAdminPacket.class) == 1, "NPC admin panel permission or duplicate");
            player.setItemInHand(InteractionHand.MAIN_HAND, ItemStack.EMPTY);
            NpcPanelService.dispatch(player, pos);
            helper.assertTrue(packets(player, OpenNpcChatPacket.class) == 1, "Offline NPC chat unavailable");
            NpcAdminStorage.removeAdmin(admin.getUUID());
            NpcPanelService.dispatch(admin, pos);
            helper.assertTrue(packets(admin, OpenNpcAdminPacket.class) == 1, "Stale NPC privileges");
            SRE.LOGGER.info("[acceptance] T29 separate NPC panels, revocation and single response passed");
        } finally {
            NpcAdminStorage.removeAdmin(admin.getUUID());
            level.setBlockAndUpdate(pos, previous);
            admin.setItemInHand(InteractionHand.MAIN_HAND, firstHand);
            player.setItemInHand(InteractionHand.MAIN_HAND, secondHand);
        }
    }
}
