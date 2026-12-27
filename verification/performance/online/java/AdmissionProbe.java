package io.wifi.starrailexpress.game;

import com.mojang.authlib.GameProfile;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.wifi.starrailexpress.util.LoginAdmission;
import net.minecraft.gametest.framework.GameTestServer;
import net.minecraft.network.Connection;
import net.minecraft.network.protocol.PacketFlow;
import net.minecraft.network.protocol.common.ClientboundPingPacket;
import net.minecraft.network.protocol.common.ServerboundPongPacket;
import net.minecraft.network.protocol.configuration.ClientboundFinishConfigurationPacket;
import net.minecraft.network.protocol.configuration.ClientboundSelectKnownPacks;
import net.minecraft.network.protocol.configuration.ConfigurationProtocols;
import net.minecraft.network.protocol.configuration.ServerboundSelectKnownPacks;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.server.network.ServerConfigurationPacketListenerImpl;

import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

/** Exercise production configuration handlers up to the final packet, without a socket or player creation. */
final class AdmissionProbe {
    static void verify(ServerLevel level) {
        var server = level.getServer();
        if (!(server instanceof GameTestServer) || !server.isSameThread() || server.getPlayerCount() != 0) {
            throw new IllegalStateException("Run the admission probe on an empty GameTest server before adding actors");
        }
        var queue = ((LoginAdmission.Owner) server).sre$loginAdmission();
        int now = server.getTickCount();
        var channels = new ArrayList<EmbeddedChannel>();
        var finished = new ArrayList<Integer>();
        var reconnect = UUID.randomUUID();
        try {
            for (int i = 0; i < 6; i++) {
                if (i == 5) channels.get(2).close().syncUninterruptibly();
                boolean sameProfile = i == 2 || i == 5;
                var profile = new GameProfile(sameProfile ? reconnect : UUID.randomUUID(), "Gate" + (sameProfile ? 2 : i));
                var connection = new Connection(PacketFlow.SERVERBOUND);
                int attempt = i;
                var channel = new EmbeddedChannel(new ChannelOutboundHandlerAdapter() {
                    @Override public void write(ChannelHandlerContext ctx, Object packet, ChannelPromise promise) {
                        if (packet instanceof ClientboundFinishConfigurationPacket) finished.add(attempt);
                        ctx.write(packet, promise);
                    }
                }, connection);
                channels.add(channel);
                var listener = new ServerConfigurationPacketListenerImpl(server, connection,
                        CommonListenerCookie.createInitial(profile, false));
                connection.setupOutboundProtocol(ConfigurationProtocols.CLIENTBOUND);
                connection.setupInboundProtocol(ConfigurationProtocols.SERVERBOUND, listener);
                listener.startConfiguration();
                var ping = outbound(channel, ClientboundPingPacket.class);
                channel.writeInbound(new ServerboundPongPacket(ping.getId()));
                var packs = outbound(channel, ClientboundSelectKnownPacks.class);
                channel.writeInbound(new ServerboundSelectKnownPacks(packs.knownPacks()));
                channel.runPendingTasks();
                if (!listener.isAcceptingMessages()) throw new AssertionError("Configuration closed early for " + i);
                if (i == 0) expect(finished, List.of(0));
            }
            expect(finished, List.of(0, 1));
            // Drive only this isolated server's admission budget. No synthetic server/world ticks.
            queue.advance(now + 1);
            expect(finished, List.of(0, 1, 3, 4));
            queue.advance(now + 2);
            expect(finished, List.of(0, 1, 3, 4, 5));
            if (server.getPlayerCount() != 0) throw new AssertionError("Unexpected player creation");
        } finally {
            for (var channel : channels) channel.finishAndReleaseAll();
            queue.advance(now);
        }
    }

    private static <T> T outbound(EmbeddedChannel channel, Class<T> type) {
        channel.runPendingTasks();
        channel.flushOutbound();
        return channel.outboundMessages().stream().filter(type::isInstance).map(type::cast)
                .findFirst().orElseThrow(() -> new AssertionError("Missing configuration packet " + type));
    }

    private static void expect(List<Integer> actual, List<Integer> expected) {
        if (!actual.equals(expected)) throw new AssertionError("Expected finish order " + expected + ", got " + actual);
    }
}
