package org.appletrain.perf;

import net.minecraft.core.UUIDUtil;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.ResourceLocation;

import java.util.UUID;

// One control message per run. Measurements never leave the local instance.
record Start(UUID run, int warmup, int seconds) implements CustomPacketPayload {
    static final Type<Start> ID = new Type<>(ResourceLocation.parse("appletrain_perf:start_v1"));
    static final StreamCodec<RegistryFriendlyByteBuf, Start> CODEC = StreamCodec.composite(
            UUIDUtil.STREAM_CODEC, Start::run, ByteBufCodecs.VAR_INT, Start::warmup,
            ByteBufCodecs.VAR_INT, Start::seconds, Start::new);

    boolean valid() {
        return warmup >= 1 && warmup <= 120 && seconds >= 5 && seconds <= 300;
    }

    @Override public Type<Start> type() { return ID; }
}
