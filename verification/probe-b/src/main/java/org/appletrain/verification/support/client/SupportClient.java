package org.appletrain.verification.support.client;

import com.habitrain.core.api.role.v3.SkillTargetGuardApi;
import com.habitrain.core.api.role.v3.action.RoleActionClientApi;
import io.wifi.starrailexpress.api.registry.RoleClientBootstrap;
import io.wifi.starrailexpress.api.role.RoleClient;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keybinding.v1.KeyBindingHelper;
import net.minecraft.client.KeyMapping;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Player;
import org.appletrain.verification.support.Support;
import org.lwjgl.glfw.GLFW;

import java.nio.ByteBuffer;
import java.util.UUID;

public final class SupportClient implements RoleClientBootstrap {
    private static final KeyMapping MARK = new KeyMapping("key.probe_b.mark", GLFW.GLFW_KEY_KP_7, "key.categories.probe_b");

    @Override
    public void register(Context context) {
        KeyBindingHelper.registerKeyBinding(MARK);
        ClientTickEvents.END_CLIENT_TICK.register(client -> {
            while (MARK.consumeClick()) {
                if (client.screen != null || client.player == null || !RoleClient.isPlayerAliveAndInSurvival()) continue;
                var role = RoleClient.getCachedPlayerRole();
                if (role == null || !Support.WATCH.location().equals(role.identifier())) continue;
                if (!(client.crosshairPickEntity instanceof Player target) || target == client.player
                        || SkillTargetGuardApi.isClientTargetEntityBlocked(target)) {
                    client.player.displayClientMessage(Component.translatable("message.probe_b.rejected"), true);
                    continue;
                }
                UUID id = target.getUUID();
                byte[] payload = ByteBuffer.allocate(16)
                        .putLong(id.getMostSignificantBits()).putLong(id.getLeastSignificantBits()).array();
                var connection = client.getConnection();
                RoleActionClientApi.instance().send(Support.MARK, payload, (action, result) -> {
                    if (!result.ok() && client.getConnection() == connection && client.player != null) {
                        client.player.displayClientMessage(Component.translatable("message.probe_b.rejected"), true);
                    }
                });
            }
        });
    }
}
