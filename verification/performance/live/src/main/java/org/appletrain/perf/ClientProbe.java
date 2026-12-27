package org.appletrain.perf;

import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayConnectionEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.client.rendering.v1.WorldRenderEvents;

public final class ClientProbe implements ClientModInitializer {
    private Window active;

    @Override public void onInitializeClient() {
        if (!Boolean.getBoolean("appletrain.perf.client")) return;
        ClientPlayNetworking.registerGlobalReceiver(Start.ID, (start, ctx) -> {
            if (active == null && start.valid() && ctx.client().player == ctx.player()) {
                active = new Window(start, "client", 0);
            }
        });
        ClientPlayConnectionEvents.DISCONNECT.register((connection, client) -> active = null);
        WorldRenderEvents.END.register(context -> {
            if (active != null && active.sample(0, 0, 0)) active = null;
        });
    }
}
