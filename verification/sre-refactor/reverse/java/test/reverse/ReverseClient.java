package test.reverse;

import com.habitrain.core.client.gui.TicketInventoryScreen;
import com.habitrain.core.network.AppleShopBuyPayload;
import io.wifi.starrailexpress.api.registry.RolePacks;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.client.SREClient;
import io.wifi.starrailexpress.client.gui.screen.ingame.LimitedInventoryScreen;
import io.wifi.starrailexpress.client.gui.screen.ingame.LimitedInventoryScreen.StoreItemWidget;
import io.wifi.starrailexpress.network.original.StoreOfferBuyPayload;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.ConnectScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.multiplayer.ServerData;
import net.minecraft.client.multiplayer.resolver.ServerAddress;
import net.minecraft.network.chat.contents.TranslatableContents;
import org.agmas.noellesroles.init.ModItems;

import static test.reverse.Signals.*;

/** Only this entrypoint links the versioned order classes. It must run on the new client. */
public final class ReverseClient implements ClientModInitializer {
    private static final String NOTICE = "message.tip.shop_version";
    private String stage = "CONNECT";
    private LimitedInventoryScreen screen;
    private int ticks, opened, clicks;

    @Override public void onInitializeClient() {
        ClientPlayNetworking.registerGlobalReceiver(Phase.TYPE, (packet, context) ->
                context.client().execute(() -> change(packet.step())));
        ClientTickEvents.END_CLIENT_TICK.register(client -> {
            try {
                tick(client);
            } catch (Exception | AssertionError | LinkageError error) {
                note("FAILED " + stage + " " + error);
                error.printStackTrace();
                if (client.getConnection() != null && ClientPlayNetworking.canSend(Receipt.TYPE))
                    ClientPlayNetworking.send(new Receipt("FAILED"));
                client.stop();
            }
        });
    }

    private void change(String next) {
        stage = next;
        ticks = 0;
        screen = null;
    }

    private void send(String step) {
        ClientPlayNetworking.send(new Receipt(step));
        change("WAIT");
    }

    private void tick(Minecraft client) {
        if (stage.equals("STOP")) {
            if (++ticks > 10) client.stop();
            return;
        }
        require(!stage.equals("FAILED") && ++ticks < 5600, "Server failure or timeout");
        if (!client.isGameLoadFinished() || client.getOverlay() != null) return;
        if (stage.equals("CONNECT")) {
            client.options.pauseOnLostFocus = false;
            client.options.renderDistance().set(3);
            client.options.framerateLimit().set(30);
            String address = "127.0.0.1:" + port();
            ConnectScreen.startConnecting(new TitleScreen(), client, ServerAddress.parseString(address),
                    new ServerData("Reverse shop test", address, ServerData.Type.LAN), false, null);
            change("HELLO");
            return;
        }
        if (client.player == null || client.level == null || stage.equals("WAIT")) return;
        require(client.getSingleplayerServer() == null && BUYER.equals(client.player.getGameProfile().getName()),
                "Expected one external test server and SreFirst");
        if (stage.equals("HELLO")) {
            if (!RolePacks.loaded() || !ClientPlayNetworking.canSend(Receipt.TYPE)) return;
            require(LEGACY.stream().allMatch(ClientPlayNetworking::canSend), "Missing legacy channel");
            require(!ClientPlayNetworking.canSend(StoreOfferBuyPayload.ID)
                    && !ClientPlayNetworking.canSend(AppleShopBuyPayload.Bound.TYPE), "Expected old server");
            note("New client with both legacy channels and neither bound channel");
            send("READY");
            return;
        }
        var shop = SREPlayerShopComponent.KEY.get(client.player);
        if (stage.equals("DONE")) {
            require(clicks == 2 && shop.balance == 2000 && shop.displayedToken() == null, "Unexpected client state");
            note("PASS two fresh notices, final balance=2000");
            marker("passed");
            send("ACK");
            change("STOP");
            return;
        }
        boolean ticket = stage.equals("TICKET");
        require((ticket && clicks == 1) || (stage.equals("CLASSIC") && clicks == 0), "Unexpected phase");
        if (ticks < 12 || SREClient.gameComponent == null || !SREClient.gameComponent.isRunning()
                || shop.balance != 2000 || notice(client)) return;
        if (screen == null || client.screen != screen) {
            screen = ticket ? LimitedInventoryScreen.create(client.player) : new LimitedInventoryScreen(client.player);
            require((screen instanceof TicketInventoryScreen) == ticket, "Wrong inventory screen");
            client.setScreen(screen);
            opened = ticks;
            return;
        }
        if (ticks - opened < 12 || screen.getShopEntries().size() != 5) return;
        int position = ticket ? 0 : 4;
        int price = ticket ? 100 : 500;
        for (var child : screen.children()) {
            if (!(child instanceof StoreItemWidget widget) || widget.index != position
                    || !widget.visible || !widget.active) continue;
            require(widget.entry.stack().is(ModItems.SINGER_MUSIC_DISC) && widget.entry.price() == price,
                    "Wrong displayed disc or catalog price");
            require(shop.displayedToken() == null && LEGACY.stream().allMatch(ClientPlayNetworking::canSend)
                    && BOUND.stream().noneMatch(ClientPlayNetworking::canSend), "Unexpected ticket or capability");
            require(widget.mouseClicked(widget.getX() + widget.getWidth() / 2.0,
                    widget.getY() + widget.getHeight() / 2.0, 0), "Button did not accept click");
            require(notice(client) && !NOTICE.equals(client.gui.overlayMessageString.getString()),
                    "No fresh localized incompatibility notice");
            require(shop.balance == 2000, "Client balance changed");
            note(stage + " position=" + position + " catalogPrice=" + price + " notice=" + NOTICE + " balance=2000");
            clicks++;
            send(stage);
            return;
        }
    }

    private boolean notice(Minecraft client) {
        var text = client.gui.overlayMessageString;
        return text != null && client.gui.overlayMessageTime > 0
                && text.getContents() instanceof TranslatableContents contents && NOTICE.equals(contents.getKey());
    }
}
