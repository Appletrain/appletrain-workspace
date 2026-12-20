package test.reverse;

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
import java.nio.file.StandardOpenOption;
import java.util.Set;

/** Direction-specific test barriers. This mod never constructs a purchase packet. */
public final class Signals implements ModInitializer {
    static final String BUYER = "SreFirst";
    static final Set<ResourceLocation> LEGACY = Set.of(ResourceLocation.parse("starrailexpress:storebuy"),
            ResourceLocation.parse("habitrain_core:apple_shop_buy"));
    static final Set<ResourceLocation> BOUND = Set.of(ResourceLocation.parse("starrailexpress:store_buy_offer_v2"),
            ResourceLocation.parse("habitrain_core:apple_shop_buy_v2"));

    public record Receipt(String step) implements CustomPacketPayload {
        static final Type<Receipt> TYPE = new Type<>(ResourceLocation.parse("appletrain_reverse_test:receipt"));
        public Type<? extends CustomPacketPayload> type() { return TYPE; }
    }

    public record Phase(String step) implements CustomPacketPayload {
        static final Type<Phase> TYPE = new Type<>(ResourceLocation.parse("appletrain_reverse_test:phase"));
        public Type<? extends CustomPacketPayload> type() { return TYPE; }
    }

    @Override public void onInitialize() {
        PayloadTypeRegistry.playC2S().register(Receipt.TYPE, StreamCodec.<FriendlyByteBuf, Receipt>of(
                (buf, packet) -> buf.writeUtf(packet.step(), 24), buf -> new Receipt(buf.readUtf(24))));
        PayloadTypeRegistry.playS2C().register(Phase.TYPE, StreamCodec.<FriendlyByteBuf, Phase>of(
                (buf, packet) -> buf.writeUtf(packet.step(), 24), buf -> new Phase(buf.readUtf(24))));
    }

    static int port() {
        int port = Integer.getInteger("pair.port", -1);
        require(port > 0 && port < 65536, "Invalid pair.port");
        return port;
    }

    static void require(boolean ok, String problem) {
        if (!ok) throw new IllegalStateException(problem);
    }

    static void note(String line) {
        System.out.println("[reverse-shop] " + line);
        try {
            Files.writeString(Path.of("reverse.txt"), line + "\n", StandardOpenOption.CREATE, StandardOpenOption.APPEND);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    static void marker(String name) {
        try {
            Files.writeString(Path.of(name), "ok", StandardOpenOption.CREATE_NEW);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
