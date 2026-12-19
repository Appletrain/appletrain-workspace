package test;

import com.habitrain.core.api.client.session.ClientSessionLifecycle;
import com.habitrain.core.scene.client.ClientReplayBoard;
import com.habitrain.core.scene.client.ReplayHistoryClient;
import com.habitrain.core.scene.client.replay.ReplayHistoryScreen;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.ConnectScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.multiplayer.ServerData;
import net.minecraft.client.multiplayer.resolver.ServerAddress;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

/** Wait for the replay received over the network and actually open it on both clients. */
public final class PairClient implements ClientModInitializer {
    private int endings;
    private int replays;
    private boolean connecting;
    private UUID previous;
    private UUID opening;

    @Override public void onInitializeClient() {
        ClientSessionLifecycle.registerParticipant("pairTest", ctx -> {
            if (ctx.trigger() == ClientSessionLifecycle.ResetTrigger.ROUND_ENDED) endings++;
        });
        ClientTickEvents.END_CLIENT_TICK.register(client -> {
            try {
                tick(client);
            } catch (IOException error) {
                throw new UncheckedIOException(error);
            }
        });
    }

    private void tick(Minecraft client) throws IOException {
        if (!client.isGameLoadFinished() || client.getOverlay() != null) return;
        if (!connecting) {
            client.options.pauseOnLostFocus = false;
            client.options.renderDistance().set(3);
            client.options.framerateLimit().set(30);
            String address = "127.0.0.1:" + Integer.getInteger("pair.port");
            ConnectScreen.startConnecting(new TitleScreen(), client, ServerAddress.parseString(address),
                    new ServerData("Pair", address, ServerData.Type.LAN), false, null);
            connecting = true;
            return;
        }
        if (Files.exists(Path.of("../server/passed"))) {
            if (endings != 2 || replays != 2) throw new AssertionError("Missing client results");
            Files.writeString(Path.of("passed"), "ok");
            client.stop();
            return;
        }
        if (client.player == null || client.level == null || client.getSingleplayerServer() != null) return;
        if (!Files.exists(Path.of("joined"))) Files.writeString(Path.of("joined"), client.player.getUUID().toString());
        if (endings == replays) return;
        if (endings != replays + 1 || endings > 2) throw new AssertionError("Duplicate settlement");
        if (opening == null) {
            UUID available = ClientReplayBoard.availableRound();
            if (!ClientReplayBoard.mapAvailable() || available == null || available.equals(new UUID(0, 0))
                    || available.equals(previous)) return;
            opening = available;
            client.setScreen(ReplayHistoryScreen.open(null, opening.toString(), false));
        } else if (ReplayHistoryClient.phase(opening) == ReplayHistoryClient.Phase.READY
                && client.screen instanceof ReplayHistoryScreen) {
            client.screen.onClose();
            previous = opening;
            opening = null;
            Files.writeString(Path.of("replay" + ++replays), previous.toString());
        }
    }
}
