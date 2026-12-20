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
            if (client.player == null || client.level == null) return;
            var value = RoleStateClientApi.instance().read(Observer.COUNT, StateScope.PLAYER, null, client.player.getUUID());
            if (value.present()) graphics.drawString(client.font, Component.translatable("hud.probe_a.progress",
                    value.value()), 8, 32, 0xFF45A380);
        });
    }
}
