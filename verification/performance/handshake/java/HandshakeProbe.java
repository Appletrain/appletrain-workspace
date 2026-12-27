package io.wifi.starrailexpress.game;

import com.google.gson.JsonParser;
import com.mojang.authlib.GameProfile;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.fabricmc.loader.api.FabricLoader;
import net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents;
import net.fabricmc.fabric.impl.networking.RegistrationPayload;
import net.fabricmc.fabric.impl.networking.server.ServerNetworkingImpl;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.gametest.framework.GameTestServer;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.nbt.Tag;
import net.minecraft.network.Connection;
import net.minecraft.network.protocol.PacketFlow;
import net.minecraft.network.protocol.common.*;
import net.minecraft.network.protocol.configuration.*;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.server.network.ServerConfigurationPacketListenerImpl;
import net.minecraft.world.level.storage.LevelResource;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/** Packet objects enter real configuration listeners. No sockets, authentication or client rendering. */
public final class HandshakeProbe implements FabricGameTest {
    private static final int COUNT = 40;
    private final List<Peer> peers = new ArrayList<>();
    private final List<String> rows = new ArrayList<>();
    private final StringBuilder csv = new StringBuilder(
            "round,server_tick,phase,known_packs,finish,ack,online,connections,verified,engine_ns\n");
    private GameTestHelper helper;
    private MinecraftServer server;
    private int originalLimit, round, first, joined, finished, leaveAt;

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 500)
    public void handshake(GameTestHelper helper) throws Exception {
        this.helper = helper;
        server = helper.getLevel().getServer();
        helper.assertTrue(server instanceof GameTestServer && server.getPlayerCount() == 0
                && server.getConnection().getConnections().isEmpty(), "Requires an empty GameTest server");
        // Register the same component sync channels as the other local GameTest peers.
        var channels = List.of("world_sync", "entity_sync", "scoreboard_sync", "team_sync").stream()
                .map(path -> ResourceLocation.fromNamespaceAndPath("cardinal-components", path)).toList();
        ServerPlayConnectionEvents.INIT.register((handler, owner) -> {
            if (owner == server && peers.stream().anyMatch(peer -> peer.id.equals(handler.player.getUUID()))) {
                ServerNetworkingImpl.getAddon(handler).handle(new RegistrationPayload(RegistrationPayload.REGISTER, channels));
            }
        });
        originalLimit = server.getPlayerList().maxPlayers;
        server.getPlayerList().maxPlayers = COUNT;
        Files.write(Path.of("loaded.txt"), FabricLoader.getInstance().getAllMods().stream()
                .map(m -> m.getMetadata().getId()).sorted().toList());
        helper.runAfterDelay(5, () -> guarded(this::begin));
    }

    private final class Peer {
        final UUID id;
        final Connection connection = new Connection(PacketFlow.SERVERBOUND);
        final EmbeddedChannel channel = new EmbeddedChannel(connection);
        ClientboundSelectKnownPacks request;
        int sentAt = -1;

        Peer(int i) {
            String name = "GateLoad" + i;
            id = UUID.nameUUIDFromBytes(name.getBytes(StandardCharsets.US_ASCII));
            var listener = new ServerConfigurationPacketListenerImpl(server, connection,
                    CommonListenerCookie.createInitial(new GameProfile(id, name), false));
            connection.setupOutboundProtocol(ConfigurationProtocols.CLIENTBOUND);
            connection.setupInboundProtocol(ConfigurationProtocols.SERVERBOUND, listener);
            server.getConnection().getConnections().add(connection);
            listener.startConfiguration();
            drain();
            helper.assertTrue(request != null && sentAt < 0, "Expected vanilla pack selection");
        }

        void drain() {
            channel.runPendingTasks();
            channel.flushOutbound();
            Object packet;
            while ((packet = channel.readOutbound()) != null) {
                try {
                    if (packet instanceof ClientboundPingPacket ping)
                        channel.writeInbound(new ServerboundPongPacket(ping.getId()));
                    if (packet instanceof ClientboundKeepAlivePacket keep)
                        channel.writeInbound(new ServerboundKeepAlivePacket(keep.getId()));
                    if (packet instanceof ClientboundSelectKnownPacks packs) request = packs;
                    if (packet instanceof ClientboundFinishConfigurationPacket) {
                        helper.assertTrue(sentAt < 0 && peers.get(finished) == this, "Duplicate or out-of-order finish");
                        sentAt = server.getTickCount();
                        finished++;
                    }
                } finally { ReferenceCountUtil.release(packet); }
            }
            helper.assertTrue(connection.isConnected(), "Connection closed before departure");
        }

        void acknowledge() {
            channel.writeInbound(ServerboundFinishConfigurationPacket.INSTANCE);
            var player = server.getPlayerList().getPlayer(id);
            helper.assertTrue(player != null && player.connection == connection.getPacketListener()
                    && player.connection.player == player && player.connection.isAcceptingMessages(), "ACK failed to place player");
            if (round > 1) helper.assertTrue(player.getTags().contains("gate_" + (round - 1)), "Stale player on reconnect");
            joined++;
        }

        void checkSave() throws Exception {
            var dir = server.getWorldPath(LevelResource.PLAYER_DATA_DIR);
            var nbt = NbtIo.readCompressed(dir.resolve(id + ".dat"), NbtAccounter.unlimitedHeap());
            helper.assertTrue(id.equals(nbt.getUUID("UUID")) && nbt.contains("Inventory")
                    && nbt.getList("Tags", Tag.TAG_STRING).stream().anyMatch(t -> ("gate_" + round).equals(t.getAsString())),
                    "Missing final player state");
            for (var category : List.of("stats", "advancements")) {
                String json = Files.readString(dir.resolveSibling(category).resolve(id + ".json"));
                helper.assertTrue(JsonParser.parseString(json).isJsonObject(), "Invalid " + category);
            }
        }
    }

    private void guarded(Runnable action) {
        try { action.run(); }
        catch (RuntimeException failure) {
            throw new IllegalStateException("Unexpected configuration error at " + server.getTickCount()
                    + " after " + joined + " joins: " + failure, failure);
        }
    }

    private void begin() {
        round++;
        first = server.getTickCount();
        joined = finished = 0;
        leaveAt = -1;
        for (int i = 0; i < COUNT; i++) peers.add(new Peer(i));
        record("prepare", 0, 0, 0);
        helper.runAfterDelay(1, () -> guarded(this::step));
    }

    private void step() {
        int now = server.getTickCount(), before = joined, prior = finished;
        helper.assertTrue(now - first < 60, "Configuration stalled");
        if (now == leaveAt) {
            for (Peer p : peers) {
                var player = server.getPlayerList().getPlayer(p.id);
                helper.assertTrue(player.addTag("gate_" + round), "Cannot add save marker");
                p.channel.close().syncUninterruptibly();
            }
            // GameTest callbacks run after the normal network pass. Run the same pass on the closed channels now.
            server.getConnection().tick();
            for (Peer p : peers) p.channel.finishAndReleaseAll();
            helper.assertTrue(server.getPlayerCount() == 0 && server.getConnection().getConnections().isEmpty(),
                    "Departure left live players or connections");
            record("leave", 0, 0, 0);
            helper.runAfterDelay(2, this::verify);
            return;
        }
        boolean packs = now == first + 1;
        for (Peer p : peers) {
            if (packs) p.channel.writeInbound(new ServerboundSelectKnownPacks(p.request.knownPacks()));
            if (p.sentAt == now - 1) p.acknowledge();
            p.drain();
        }
        helper.assertTrue(joined == server.getPlayerCount(), "Unexpected online count");
        if (joined == COUNT && leaveAt < 0) leaveAt = now + 3;
        record(packs ? "packs" : joined > before ? "join" : "hold", packs ? COUNT : 0, finished - prior, joined - before);
        helper.runAfterDelay(1, () -> guarded(this::step));
    }

    private void record(String phase, int packs, int finish, int ack) {
        int tick = server.getTickCount();
        helper.assertTrue(tick == first + rows.size(), "Missing server tick");
        rows.add(round + "," + tick + "," + phase + "," + packs + "," + finish + "," + ack + ","
                + server.getPlayerCount() + "," + server.getConnection().getConnections().size());
    }

    private void verify() {
        try {
            for (Peer p : peers) p.checkSave();
            var times = server.getTickTimesNanos();
            helper.assertTrue(server.getTickCount() - first < times.length, "Expired engine timing");
            for (int i = 0; i < rows.size(); i++) {
                csv.append(rows.get(i)).append(',').append(i == rows.size() - 1 ? COUNT : 0)
                        .append(',').append(times[Math.floorMod(first + i, times.length)]).append('\n');
            }
            Files.writeString(Path.of("handshake.csv"), csv);
            peers.clear();
            rows.clear();
            if (round < 4) helper.runAfterDelay(5, () -> guarded(this::begin));
            else {
                server.getPlayerList().maxPlayers = originalLimit;
                helper.succeed();
            }
        } catch (Exception e) { throw new IllegalStateException(e); }
    }
}
