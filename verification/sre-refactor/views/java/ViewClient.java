package test.views;

import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SRERoleWorldComponent;
import io.wifi.starrailexpress.client.gui.RoundTextRenderer;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.message.v1.ClientReceiveMessageEvents;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.ConnectScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.multiplayer.ServerData;
import net.minecraft.client.multiplayer.resolver.ServerAddress;
import org.agmas.noellesroles.role.ModRoles;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

/** Probe the decoded client view before the next network update, in separate JVMs. */
public final class ViewClient implements ClientModInitializer {
    private boolean connecting, joined, rejoin;
    private int step;

    @Override public void onInitializeClient() {
        ClientReceiveMessageEvents.GAME.register((message, overlay) -> {
            var data = message.getString().split("/");
            if (data.length != 3 || !"view-check".equals(data[0])) return;
            var client = Minecraft.getInstance();
            if (++step != Integer.parseInt(data[1])) throw new AssertionError("Out-of-order view " + step);
            var target = UUID.fromString(data[2]);
            var own = client.player.getUUID();
            var roles = SREGameWorldComponent.KEY.get(client.level);
            var raw = SRERoleWorldComponent.KEY.get(client.level);
            boolean first = client.getUser().getName().equals("SreFirst");
            boolean inspected = first ? step == 4 : step == 2 || step == 8;
            boolean teammate = step == 5 && first;
            boolean spectator = step == 6 && !first;
            var expected = teammate ? ModRoles.JESTER : inspected && first ? ModRoles.MERCENARY
                    : inspected || spectator ? TMMRoles.CIVILIAN : null;
            var actual = roles.getVisibleRole(target);
            var detail = "step=" + step + " count=" + roles.getRoles().size() + " target="
                    + (actual == null ? "-" : actual.identifier()) + " inspected=" + roles.isInspected(target)
                    + " teammate=" + roles.isVisibleTeammate(target) + " revision=" + raw.viewRevision();
            if (actual != expected || roles.isInspected(target) != inspected || roles.isVisibleTeammate(target) != teammate
                    || roles.getRoles().size() != (expected == null ? 1 : 2) || roles.getVisibleRole(own) == null
                    || raw.incompatibleView() || !RoundTextRenderer.lastRole.isEmpty()) {
                throw new AssertionError("Unexpected view " + detail);
            }
            write("ack-" + step, detail);
            if (step == 8 && !first) rejoin = true;
        });
        ClientTickEvents.END_CLIENT_TICK.register(this::tick);
    }

    private void tick(Minecraft client) {
        if (!client.isGameLoadFinished() || client.getOverlay() != null) return;
        if (Files.exists(Path.of("../server/passed"))) {
            if (step != 9) throw new AssertionError("Missing steps");
            write("passed", "ok");
            client.stop();
            return;
        }
        if (rejoin) {
            rejoin = false;
            connecting = joined = false;
            client.level.disconnect();
            client.disconnect(new TitleScreen());
            if (client.getConnection() != null || !RoundTextRenderer.lastRole.isEmpty()) {
                throw new AssertionError("Stale view at disconnect");
            }
            return;
        }
        if (!connecting) {
            client.options.pauseOnLostFocus = false;
            client.options.renderDistance().set(3);
            client.options.framerateLimit().set(30);
            String address = "127.0.0.1:" + Integer.getInteger("pair.port");
            ConnectScreen.startConnecting(new TitleScreen(), client, ServerAddress.parseString(address),
                    new ServerData("View check", address, ServerData.Type.LAN), false, null);
            connecting = true;
        } else if (!joined && client.player != null && client.level != null && client.screen == null
                && client.getConnection().getPlayerInfo(client.player.getUUID()) != null) {
            if (client.getSingleplayerServer() != null) throw new AssertionError("Expected a dedicated server");
            write(step == 0 ? "ack-0" : "rejoined", "ok");
            joined = true;
        }
    }

    private static void write(String name, String text) {
        try {
            Files.writeString(Path.of(name), text);
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }
}
