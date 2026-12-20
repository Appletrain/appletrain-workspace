package probe.a;

import com.habitrain.core.api.role.v3.state.RoleStateClientApi;
import com.habitrain.core.api.role.v3.state.StateScope;
import io.wifi.starrailexpress.api.registry.RoleClientBootstrap;
import net.minecraft.client.Minecraft;
import net.minecraft.network.chat.Component;

public final class ObserverClient implements RoleClientBootstrap {
    @Override public void register(Context context) {
        context.hud(Observer.ROLE.location(), (graphics, partialTick) -> {
            var client = Minecraft.getInstance();
            if (client.player == null || client.level == null || client.player.isSpectator()) return;
            var slot = RoleStateClientApi.instance().read(Observer.VIEW, StateScope.PLAYER, null, client.player.getUUID());
            if (!slot.present() || slot.value() == null) return;
            var value = slot.value();
            graphics.drawString(client.font, Component.translatable("hud.probe_a.progress", value.count()), 8, 32, 0xFF45A380);
            long remaining = value.until() - client.level.getGameTime();
            if (remaining > 0 && !value.current().isEmpty()) {
                graphics.drawString(client.font, Component.translatable("hud.probe_a.remaining", (remaining + 19) / 20),
                        8, 44, 0xFFFFFFFF);
            }
        });
    }
}
