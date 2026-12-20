package test.shop;

import com.habitrain.core.client.gui.TicketInventoryScreen;
import com.habitrain.core.network.AppleShopBuyPayload;
import io.wifi.starrailexpress.api.registry.RolePacks;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.client.SREClient;
import io.wifi.starrailexpress.client.gui.screen.ingame.LimitedInventoryScreen;
import io.wifi.starrailexpress.client.gui.screen.ingame.LimitedInventoryScreen.StoreItemWidget;
import io.wifi.starrailexpress.client.gui.screen.ingame.ShopDisplayV2;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.ConnectScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.multiplayer.ServerData;
import net.minecraft.client.multiplayer.resolver.ServerAddress;
import net.minecraft.network.chat.contents.TranslatableContents;
import test.shop.ShopSignals.Signal;

import static test.shop.ShopSignals.require;

/** The legacy path uses only classes and members present on the old L1 and Core. */
public final class ShopClient implements ClientModInitializer {
    private final ShopSignals.Report report = new ShopSignals.Report();
    private final boolean legacy = Boolean.getBoolean("shop.legacy");
    private boolean other;
    private boolean observed;
    private String step = "CONNECT";
    private int ticks;
    private LimitedInventoryScreen screen;
    private int opened;

    @Override public void onInitializeClient() {
        ClientPlayNetworking.registerGlobalReceiver(Signal.TYPE, (packet, context) ->
                context.client().execute(() -> next(packet.step())));
        ClientTickEvents.END_CLIENT_TICK.register(client -> {
            try {
                tick(client);
            } catch (Exception | AssertionError | LinkageError error) {
                report.note("Failed at " + step + " " + error);
                report.write("FAILED");
                error.printStackTrace();
                if (client.getConnection() != null && ClientPlayNetworking.canSend(Signal.TYPE)) {
                    ClientPlayNetworking.send(new Signal("FAILED"));
                }
                client.stop();
            }
        });
    }

    private void next(String name) {
        report.note("Phase " + name);
        if (!name.equals("STOP")) report.write("RUNNING");
        step = name;
        ticks = 0;
        screen = null;
    }

    private void send(String name) {
        report.note("Sent " + name);
        ClientPlayNetworking.send(new Signal(name));
        next("WAIT");
    }

    private void tick(Minecraft client) {
        if (step.equals("STOP")) {
            if (++ticks > 10) client.stop();
            return;
        }
        require(!step.equals("FAILED"), "Server rejected verification");
        require(++ticks < 5600, "Timeout");
        if (!client.isGameLoadFinished() || client.getOverlay() != null) return;
        if (step.equals("CONNECT")) {
            client.options.pauseOnLostFocus = false;
            client.options.renderDistance().set(3);
            client.options.framerateLimit().set(30);
            String address = "127.0.0.1:" + ShopSignals.port();
            ConnectScreen.startConnecting(new TitleScreen(), client, ServerAddress.parseString(address),
                    new ServerData("Shop test", address, ServerData.Type.LAN), false, null);
            next("HELLO");
            return;
        }
        if (client.player == null || client.level == null) return;
        require(client.getSingleplayerServer() == null, "Expected external server");
        if (step.equals("HELLO")) {
            if (!RolePacks.loaded() || !ClientPlayNetworking.canSend(Signal.TYPE)) return;
            String name = client.player.getGameProfile().getName();
            other = name.equals("SreOther");
            require(other || name.equals("SreBuyer"), "Unexpected client name");
            report.note(name + " legacy=" + legacy);
            send(other ? "OTHER" : legacy ? "HELLO_LEGACY" : "HELLO");
            return;
        }
        if (other && SREClient.gameComponent != null && SREClient.gameComponent.isRunning()) {
            for (var player : client.level.players()) {
                if (player.getGameProfile().getName().equals("SreBuyer")) {
                    require(SREPlayerShopComponent.KEY.get(player).balance == 0, "Observer saw buyer balance");
                    observed = true;
                }
            }
        }
        if (step.equals("DONE")) {
            require(!other || observed, "No observer visibility sample");
            report.note(other ? "Buyer balance private" : "Server verified purchases");
            report.write("PASS");
            ClientPlayNetworking.send(new Signal("ACK"));
            next("STOP");
            return;
        }
        if (step.equals("WAIT") || other) return;
        int balance = SREPlayerShopComponent.KEY.get(client.player).balance;
        switch (step) {
            case "FIRST" -> {
                if (balance != 2000) return;
                var widget = button(client, false, 5, 4, 500);
                if (widget == null) return;
                report.note("Classic position=4 displayed=500 balance=" + balance);
                if (legacy) {
                    widget.onPress();
                    next("OLD_NOTICE");
                } else {
                    ShopDisplayV2.first(widget);
                    send("PRESSED");
                }
            }
            case "OLD_NOTICE", "APPLE_NOTICE" -> {
                require(balance == 2000, "Legacy debit");
                if (!notice(client, "message.tip.shop_version")) return;
                report.note(step + " visible at balance=" + balance);
                if (step.equals("OLD_NOTICE")) next("APPLE_LEGACY");
                else send("DENIED");
            }
            case "APPLE_LEGACY" -> {
                if (ticks < 65 || notice(client, "message.tip.shop_version")) return;
                require(ClientPlayNetworking.canSend(AppleShopBuyPayload.TYPE), "Missing legacy apple channel");
                ClientPlayNetworking.send(new AppleShopBuyPayload(4, 1L, 0));
                next("APPLE_NOTICE");
            }
            case "CAPTURE" -> {
                if (balance != 1500) return;
                var widget = button(client, false, 5, 0, 100);
                if (widget == null || !ShopDisplayV2.capture(widget)) return;
                report.note("Classic paid 500. Captured old position=0 displayed=100 balance=" + balance);
                send("ARMED");
            }
            case "REORDERED" -> {
                if (balance != 2000) return;
                var widget = button(client, true, 4, 0, 500);
                if (widget == null) return;
                ShopDisplayV2.stale(widget);
                require(notice(client, "message.tip.shop_quote_changed"), "Missing stale button notice");
                report.note("Old click rejected locally. Replayed old order to server. Ticket position=0 displayed=500");
                send("STALE");
            }
            case "CURRENT" -> {
                require(balance == 2000, "Stale order changed balance");
                var widget = button(client, true, 4, 0, 500);
                if (widget == null) return;
                ShopDisplayV2.current(widget);
                send("BOUGHT");
            }
            case "VERIFY" -> {
                if (balance != 1500) return;
                report.note("Ticket paid 500 balance=" + balance);
                send("VERIFIED");
            }
            default -> throw new IllegalStateException("Unexpected server signal " + step);
        }
    }

    private StoreItemWidget button(Minecraft client, boolean ticket, int count, int index, int price) {
        if (ticks < 12 || SREClient.gameComponent == null || !SREClient.gameComponent.isRunning()) return null;
        if (screen == null || client.screen != screen) {
            screen = ticket ? LimitedInventoryScreen.create(client.player) : new LimitedInventoryScreen(client.player);
            require((screen instanceof TicketInventoryScreen) == ticket, "Incorrect inventory UI");
            client.setScreen(screen);
            opened = ticks;
            return null;
        }
        if (ticks - opened < 12 || screen.getShopEntries().size() != count) return null;
        for (var child : screen.children()) {
            if (child instanceof StoreItemWidget widget && widget.index == index && widget.visible && widget.active) {
                require(widget.entry.price() == price, "Unexpected widget price " + widget.entry.price());
                return widget;
            }
        }
        return null;
    }

    private boolean notice(Minecraft client, String key) {
        var text = client.gui.overlayMessageString;
        if (text == null || client.gui.overlayMessageTime <= 0) return false;
        return text.getContents() instanceof TranslatableContents contents && key.equals(contents.getKey())
                || key.equals("message.tip.shop_version") && text.getString().contains("Shop versions are incompatible");
    }
}
