package test.shop;

import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.networking.v1.PayloadTypeRegistry;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;

/** Test coordination only. Purchases always use the installed gameplay mod's own packets. */
public final class ShopSignals implements ModInitializer {
    public record Signal(String step) implements CustomPacketPayload {
        public static final Type<Signal> TYPE = new Type<>(ResourceLocation.parse("appletrain_shop_test:step"));
        static final StreamCodec<FriendlyByteBuf, Signal> CODEC = StreamCodec.of(
                (buffer, packet) -> buffer.writeUtf(packet.step, 48), buffer -> new Signal(buffer.readUtf(48)));
        @Override public Type<? extends CustomPacketPayload> type() { return TYPE; }
    }

    @Override public void onInitialize() {
        PayloadTypeRegistry.playC2S().register(Signal.TYPE, Signal.CODEC);
        PayloadTypeRegistry.playS2C().register(Signal.TYPE, Signal.CODEC);
    }

    static int port() {
        int port = Integer.getInteger("pair.port", -1);
        require(port > 0 && port < 65536, "Invalid pair.port");
        return port;
    }

    static void require(boolean condition, String message) {
        if (!condition) throw new IllegalStateException(message);
    }

    static final class Report {
        private final StringBuilder lines = new StringBuilder();

        void note(String line) {
            System.out.println("[shop-probe] " + line);
            lines.append(line).append('\n');
        }

        void write(String status) {
            try {
                Files.writeString(Path.of("shop.txt"), status + "\n" + lines);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        }
    }
}
