package io.wifi.starrailexpress.client.gui.screen.ingame;

import io.wifi.starrailexpress.client.gui.screen.ingame.LimitedInventoryScreen.StoreItemWidget;
import io.wifi.starrailexpress.network.original.StoreOfferBuyPayload;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;

/** Loaded only on a v2 client. Read the actual order cached by the widget's price renderer. */
public final class ShopDisplayV2 {
    private static StoreOfferBuyPayload first;
    private static StoreOfferBuyPayload previous;
    private static StoreItemWidget oldButton;

    private static StoreOfferBuyPayload order(StoreItemWidget widget, String id, int price) {
        var order = widget.displayedOrder(ClientPlayNetworking.canSend(StoreOfferBuyPayload.ID));
        if (order == null || !order.key().role().toString().equals("noellesroles:singer")
                || !order.key().id().equals(id) || order.displayedPrice() != price) {
            throw new IllegalStateException("Wrong rendered quote for " + id);
        }
        return order;
    }

    public static void first(StoreItemWidget widget) {
        first = order(widget, "disc_5", 500);
        widget.onPress();
    }

    public static boolean capture(StoreItemWidget widget) {
        var displayed = order(widget, "disc_1", 100);
        if (first.token().equals(displayed.token())) return false;
        previous = displayed;
        oldButton = widget;
        return true;
    }

    public static void stale(StoreItemWidget current) {
        var active = order(current, "disc_5", 500);
        if (previous.token().equals(active.token())) throw new IllegalStateException("Ticket reused across rounds");
        oldButton.onPress();
        // Exercise the server independently of the old button's own local rejection.
        ClientPlayNetworking.send(previous);
        oldButton = null;
        previous = null;
    }

    public static void current(StoreItemWidget widget) {
        order(widget, "disc_5", 500);
        widget.onPress();
    }
}
