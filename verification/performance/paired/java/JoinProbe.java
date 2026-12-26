package test;

import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.rendering.v1.WorldRenderEvents;
import net.minecraft.client.gui.screens.ConnectScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.multiplayer.ServerData;
import net.minecraft.client.multiplayer.resolver.ServerAddress;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;

/** Test source only. Never bundled with the installable mod. */
public final class JoinProbe implements ClientModInitializer {
    private final boolean hideHud = Boolean.getBoolean("perf.hideHud");
    private boolean connecting, ready;
    private int frames;

    @Override public void onInitializeClient() {
        LoadedMods.check();
        WorldRenderEvents.END.register(context -> frames++);
        ClientTickEvents.END_CLIENT_TICK.register(client -> {
            if (ready && client.options.hideGui != hideHud) throw new AssertionError("Unexpected HUD toggle");
            if (!client.isGameLoadFinished() || client.getOverlay() != null) return;
            if (!connecting) {
                client.options.pauseOnLostFocus = false;
                client.options.renderDistance().set(3);
                client.options.framerateLimit().set(60);
                client.options.enableVsync().set(false);
                String address = "127.0.0.1:" + Integer.getInteger("perf.port");
                ConnectScreen.startConnecting(new TitleScreen(), client, ServerAddress.parseString(address),
                        new ServerData("Perf", address, ServerData.Type.LAN), false, null);
                connecting = true;
            } else if (!ready && frames >= 10 && client.level != null && client.player != null && client.screen == null) {
                try {
                    client.options.hideGui = hideHud;
                    Files.writeString(Path.of("ready"), "ok");
                    ready = true;
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
            } else if (ready && Files.exists(Path.of("../server/passed"))) {
                client.stop();
            }
        });
    }
}
