package example;

import io.wifi.starrailexpress.game.WinnerIds;
import io.wifi.starrailexpress.network.original.StoreOfferBuyPayload;
import io.wifi.starrailexpress.shop.OfferKey;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.resources.ResourceLocation;

/** Compile-only consumer of the named role header. No implementation or client classes. */
public final class QuoteAndWinnerProbe {
    public static String label(String prefix, String qualifiedWinner) {
        return WinnerIds.translationKey(prefix, qualifiedWinner);
    }

    public static boolean matches(StoreOfferBuyPayload original, ResourceLocation role, String offerId) {
        OfferKey key = original.key();
        ResourceLocation owner = key.role();
        String id = key.id();
        return owner.equals(role) && id.equals(offerId);
    }

    public static void forward(FriendlyByteBuf input, FriendlyByteBuf output) {
        StreamCodec<FriendlyByteBuf, StoreOfferBuyPayload> codec = StoreOfferBuyPayload.CODEC;
        StoreOfferBuyPayload original = codec.decode(input);
        codec.encode(output, original);
    }
}
