package test;

import com.habitrain.core.api.client.session.ClientSessionLifecycle;
import com.habitrain.core.api.role.v3.client.RoleClientExtensionApi;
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
import java.util.Set;
import java.util.TreeSet;
import java.util.UUID;

/** Wait for the replay received over the network and actually open it on both clients. */
public final class PairClient implements ClientModInitializer {
    private static final Set<String> REQUIRED_INITIALIZERS = Set.of(
            "legion", "b_js", "wofen", "pathsrole", "projektred", "tulpaaddon", "morpheus");
    private int endings;
    private int replays;
    private boolean connecting;
    private boolean disconnected;
    private boolean checked;
    private int originalMinimum;
    private UUID previous;
    private UUID opening;
    private final Set<String> priorRecords = Set.of(System.getProperty("pair.previous", "").split(","));
    private boolean priorBoardSeen;
    private long waitStarted;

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
            if (disconnected && !Files.exists(Path.of("../server/rejoin"))) return;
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
        if (!checked) {
            verifyCatalog(client);
            return;
        }
        if (endings == replays) return;
        if (endings != replays + 1 || endings > 2) throw new AssertionError("Duplicate settlement");
        if (waitStarted == 0) waitStarted = System.nanoTime();
        if (System.nanoTime() - waitStarted > 90_000_000_000L) {
            throw new AssertionError("Replay timed out, round=" + endings + " priorBoard=" + priorBoardSeen
                    + " mapReady=" + ClientReplayBoard.mapAvailable()
                    + " phase=" + (opening == null ? "waiting" : ReplayHistoryClient.phase(opening))
                    + " open=" + (client.screen instanceof ReplayHistoryScreen));
        }
        if (opening == null) {
            UUID available = ClientReplayBoard.availableRound();
            if (!ClientReplayBoard.mapAvailable() || available == null || available.equals(new UUID(0, 0))
                    || available.equals(previous)) return;
            // A restored world advertises the old board until the current capture is published.
            if (priorRecords.contains(available.toString())) {
                if (!priorBoardSeen) Files.writeString(Path.of("prior-board"), "ignored");
                priorBoardSeen = true;
                return;
            }
            opening = available;
            client.setScreen(ReplayHistoryScreen.open(null, opening.toString(), false));
        } else if (ReplayHistoryClient.phase(opening) == ReplayHistoryClient.Phase.READY
                && client.screen instanceof ReplayHistoryScreen) {
            client.screen.onClose();
            previous = opening;
            opening = null;
            waitStarted = 0;
            Files.writeString(Path.of("replay" + ++replays), previous.toString());
        }
    }

    private void verifyCatalog(Minecraft client) throws IOException {
        var snapshot = com.habitrain.core.client.role.RoleSnapshotState.INSTANCE.get();
        var handshake = com.habitrain.core.client.role.RoleHandshakeState.INSTANCE;
        var manifest = handshake.serverManifest();
        var flower = io.wifi.starrailexpress.api.TMMRoles.getRole(
                net.minecraft.resources.ResourceLocation.parse("habitrain_core:flower_girl"));
        if (snapshot == null || manifest == null || flower == null
                || !io.wifi.starrailexpress.api.registry.RolePacks.loaded()
                || !snapshot.lobbySnapshotId().equals(manifest.lobbySnapshotId())
                || !snapshot.definitionHash().equals(manifest.definitionHash())) return;
        com.habitrain.core.role.config.PairDeclarations.capture();
        if (!handshake.isOk()) throw new AssertionError("Role handshake " + handshake.status() + " " + handshake.message());
        var required = new TreeSet<String>();
        for (var provider : manifest.providers()) {
            if (provider.requiredClient()) required.add(provider.providerId());
        }
        var committed = RoleClientExtensionApi.instance().loadedProviderIds();
        if (!required.containsAll(REQUIRED_INITIALIZERS) || !committed.containsAll(required)) {
            throw new AssertionError("Client initializers required by server " + required + ", committed " + committed);
        }
        if (!Files.exists(Path.of("initial"))) {
            if (client.getConnection().getPlayerInfo(client.player.getUUID()) == null) return;
            originalMinimum = flower.defaultEnableNeedPlayerCount;
            if (originalMinimum == 19) throw new AssertionError("Unexpected initial minimum");
            PairRoleViews.verify(client);
            Files.write(Path.of("providers.txt"), required);
            Files.writeString(Path.of("initial"), snapshot.lobbySnapshotId());
        }
        var changed = Path.of("../server/changed");
        var restored = Path.of("../server/restored");
        if (Files.exists(restored) && Files.readString(restored).equals(snapshot.lobbySnapshotId())) {
            if (flower.defaultEnableNeedPlayerCount != originalMinimum) throw new AssertionError("Stale restored minimum");
            Files.writeString(Path.of("restored"), snapshot.lobbySnapshotId());
            checked = true;
        } else if (Files.exists(changed) && Files.readString(changed).equals(snapshot.lobbySnapshotId())) {
            if (flower.defaultEnableNeedPlayerCount != 19) throw new AssertionError("Mismatched native catalog");
            if (!Files.exists(Path.of("changed"))) Files.writeString(Path.of("changed"), snapshot.lobbySnapshotId());
            if (disconnected && !Files.exists(Path.of("rejoined"))) {
                if (client.getConnection().getPlayerInfo(client.player.getUUID()) == null) return;
                if (!Files.readString(Path.of("joined")).equals(client.player.getUUID().toString()))
                    throw new AssertionError("Reconnect changed player identity");
                if (!Files.readAllLines(Path.of("providers.txt")).equals(java.util.List.copyOf(required)))
                    throw new AssertionError("Required providers changed across reconnect");
                PairRoleViews.verify(client);
                Files.writeString(Path.of("rejoined"), snapshot.lobbySnapshotId());
            } else if (!disconnected && client.getUser().getName().equals("pair_two")
                    && Files.exists(Path.of("../server/leave"))) {
                disconnected = true;
                connecting = false;
                client.level.disconnect();
                client.disconnect(new TitleScreen());
            }
        }
    }
}
