package test.challenge;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.habitrain.core.api.role.v3.RoleKey;
import com.habitrain.core.api.role.v3.state.StateScope;
import com.habitrain.core.client.role.RoleStateClientCache;
import com.habitrain.core.network.RoleStateSyncPayload;
import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.game.WinnerIds;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.message.v1.ClientReceiveMessageEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.ConnectScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.multiplayer.ServerData;
import net.minecraft.client.multiplayer.resolver.ServerAddress;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.network.chat.contents.TranslatableContents;
import org.agmas.noellesroles.packet.UnifiedSkillInputC2SPacket;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

public final class ChallengeClient implements ClientModInitializer {
    static final ResourceLocation PROGRESS = ResourceLocation.fromNamespaceAndPath(Discovery.observer(), "progress");
    static final RoleKey ROLE = RoleKey.of(Discovery.observer(), "watch");
    private static final String VARIANT = System.getProperty("probe.variant", "f");
    private static final boolean MIXED = VARIANT.startsWith("both");
    private final SupportMessages support = new SupportMessages();
    private static int ownPackets;
    private static volatile boolean awaitingRestore;
    private static volatile boolean travelling;
    private static boolean restoredFromSnapshot;
    private static volatile String failure;
    private static final java.util.Set<Long> decoded = java.util.concurrent.ConcurrentHashMap.newKeySet();
    private static volatile UUID localId;
    private boolean connecting, joined, reconnect;
    private int receiveTicks, disconnectedTicks, restoreTicks;
    private String last = "ready";
    private UUID id;
    private boolean first;

    public static void wire(RoleStateSyncPayload payload) {
        // The network constructor delegates to the canonical constructor.
        if (!decoded.add(payload.revision())) return;
        if (payload.snapshot() || payload.snapshotBegin() || payload.snapshotEnd()
                || payload.id() != null && payload.id().getNamespace().startsWith("probe_")) {
            note("wire=" + payload.id() + " rev=" + payload.revision() + " snap=" + payload.snapshotId());
        }
        if (payload.id() != null && payload.id().getNamespace().startsWith("probe_")
                && (!java.util.Objects.equals(payload.ownerPlayerId(), localId) || !payload.id().getPath().equals("progress"))) {
            failure = "Unpermitted decoded slot " + payload.id();
        }
        if (travelling && PROGRESS.equals(payload.id()) && !payload.removed() && payload.encoded() != null) {
            var state = JsonParser.parseString(new String(payload.encoded(), StandardCharsets.UTF_8)).getAsJsonObject();
            if (state.get("count").getAsInt() != 0 || !state.get("current").getAsString().isEmpty()
                    || state.get("until").getAsLong() != 0) failure = "Progress retransmitted after world switch";
        }
    }

    public static void inspect(RoleStateSyncPayload payload) {
        if (payload != null && (payload.snapshotBegin() || payload.snapshotEnd())) {
            note("cache=" + payload.revision() + " snap=" + payload.snapshotId());
        }
        if (payload == null || payload.id() == null || !payload.id().getNamespace().startsWith("probe_")) return;
        var client = Minecraft.getInstance();
        boolean own = client.getUser().getProfileId().equals(payload.ownerPlayerId());
        if (!own || !payload.id().getPath().equals("progress")) failure = "Unexpected private slot " + payload.id();
        if (payload.id().equals(PROGRESS) && !payload.removed()) {
            ownPackets++;
            if (awaitingRestore) {
                var value = JsonParser.parseString(new String(payload.encoded(), StandardCharsets.UTF_8)).getAsJsonObject();
                if (!value.get("current").getAsString().isEmpty() || value.get("until").getAsLong() != 0) {
                    failure = "Restored an expired target";
                }
                if (payload.snapshot() && value.get("count").getAsInt() == 1) restoredFromSnapshot = true;
            }
        }
        note("packet=" + payload.id() + " owner=" + own + " removed=" + payload.removed()
                + " snapshot=" + payload.snapshot() + " revision=" + payload.revision());
    }

    @Override public void onInitializeClient() {
        HudFrames.initialize();
        ClientReceiveMessageEvents.GAME.register((message, overlay) -> {
            if (message.getContents() instanceof TranslatableContents text) support.accept(text.getKey());
            if (!message.getString().startsWith("challenge/")) return;
            var client = Minecraft.getInstance();
            last = message.getString().substring("challenge/".length());
            HudFrames.begin(last, first);
            check(failure == null, failure);
            // Core queues updates on the client executor. Chat can arrive in the same network batch.
            receiveTicks = 2;
        });
        ClientTickEvents.END_CLIENT_TICK.register(this::tick);
    }

    private void observe(Minecraft client) {
        var payload = RoleStateClientCache.forSlot(PROGRESS, ROLE, StateScope.PLAYER, null, id);
        JsonObject view = payload == null || payload.encoded() == null ? null
                : JsonParser.parseString(new String(payload.encoded(), StandardCharsets.UTF_8)).getAsJsonObject();
        int count = view == null ? 0 : view.get("count").getAsInt();
        String target = view == null ? "" : view.get("current").getAsString();
        long until = view == null ? 0 : view.get("until").getAsLong();
        note("step=" + last + " count=" + count + " hasTarget=" + !target.isEmpty() + " until=" + until);
        boolean owner = last.startsWith("swap_") ? !first : first;
        if (!owner) check(payload == null, "Unauthorized progress " + last);
        if (MIXED || last.startsWith("g_")) {
            support.verify(client, first, last, id);
            if (last.startsWith("g_")) {
                check(payload == null, "Unexpected observer slot on support-only client");
                if (first && last.endsWith("_leave")) reconnect = true;
                return;
            }
        }
        switch (last) {
            case "marked", "again", "extended", "refreshed", "leave", "death", "swap_marked", "target_marked", "world_marked" -> {
                if (owner) {
                    var other = client.getConnection().getPlayerInfo(first ? "SreSecond" : "SreFirst");
                    check(other != null && target.equals(other.getProfile().getId().toString())
                            && count == 1 && until > 0 && ownPackets > 0, "Missing owner mark at " + last);
                }
                if (last.equals("leave") && first) reconnect = true;
                if (last.equals("world_marked") && first) travelling = true;
            }
            case "expired", "rejoined", "dead" -> {
                if (owner) check(count == 1 && target.isEmpty() && until == 0, "Stale mark after " + last);
                if (last.equals("rejoined")) {
                    if (owner) check(restoredFromSnapshot, "No fresh owner snapshot at rejoin");
                    awaitingRestore = false;
                }
            }
            case "veto" -> {
                if (owner) check(count == 2 && !target.isEmpty(), "Missing second target");
            }
            case "cast" -> {
                check(payload == null, "Old mirror at next game");
                if (owner) {
                    var other = client.getConnection().getPlayerInfo("SreSecond");
                    check(other != null, "Missing target");
                    var packet = new UnifiedSkillInputC2SPacket(0, RoleSkill.Phase.PRESS, other.getProfile().getId());
                    ClientPlayNetworking.send(packet);
                    ClientPlayNetworking.send(packet);
                }
            }
            case "won" -> {
                check(payload == null, "Slot was not removed " + last);
                for (String prefix : java.util.List.of("announcement.star.win.", "game.win.star.")) {
                    String key = WinnerIds.translationKey(prefix, ROLE.location().toString());
                    check(key.equals(prefix + Discovery.observer() + ".watch") && net.minecraft.locale.Language.getInstance().has(key),
                            "Missing namespaced victory translation " + key);
                }
            }
            case "target_away", "target_back", "world_away", "world_back" -> {
                var expected = (first ? last.equals("world_away") : last.equals("target_away"))
                        ? net.minecraft.world.level.Level.NETHER : net.minecraft.world.level.Level.OVERWORLD;
                check(client.level != null && client.level.dimension() == expected, "Unexpected dimension " + last);
                if (first && last.startsWith("target_")) {
                    check(count == 1 && target.isEmpty() && until == 0, "Incorrect owner state at " + last);
                } else {
                    check(payload == null, "Cross-world progress mirror at " + last);
                }
            }
            case "lost", "clean", "mixed_cast", "swap_lost", "swap_clean", "world_clean" ->
                    check(payload == null, "Slot was not removed " + last);
            default -> throw new AssertionError("Unknown checkpoint " + last);
        }
    }

    private void tick(Minecraft client) {
        check(failure == null, failure);
        if (!client.isGameLoadFinished() || client.getOverlay() != null) return;
        if (receiveTicks > 0 && --receiveTicks == 0) {
            if (HudFrames.pending()) {
                receiveTicks = 1;
                return;
            }
            if (last.equals("rejoined") && first && restoreTicks++ < 40 && (!restoredFromSnapshot
                    || RoleStateClientCache.forSlot(PROGRESS, ROLE, StateScope.PLAYER, null, id) == null)) {
                receiveTicks = 1;
                return;
            }
            observe(client);
            write("ack-" + last);
            return;
        }
        if (Files.exists(Path.of("../server/complete"))) {
            check(last.equals("world_clean") || last.equals("g_clean"), "Incomplete checkpoints");
            note("observedA=" + ownPackets);
            write("passed");
            client.stop();
            return;
        }
        if (reconnect) {
            if (!Files.isRegularFile(Path.of("../server/armed-" + last))) return;
            reconnect = connecting = joined = false;
            client.level.disconnect();
            client.disconnect(new TitleScreen());
            check(client.getConnection() == null && client.level == null, "Old client connection");
            disconnectedTicks = 1;
            return;
        }
        if (disconnectedTicks > 0) {
            // Netty posts DISCONNECT asynchronously. Allow a full END_CLIENT_TICK for Core cleanup.
            if (++disconnectedTicks <= 2) return;
            check(RoleStateClientCache.forSlot(PROGRESS, ROLE, StateScope.PLAYER, null, id) == null,
                    "Old state after disconnect");
            check(SupportMessages.state(id) == null, "Old support state after disconnect");
            if (!Files.exists(Path.of("../server/offline-" + last))) return;
            note("disconnectedClean=true ticks=" + disconnectedTicks);
            restoredFromSnapshot = false;
            awaitingRestore = !last.startsWith("g_");
            decoded.clear();
            disconnectedTicks = 0;
        }
        if (!connecting) {
            localId = client.getUser().getProfileId();
            client.options.pauseOnLostFocus = false;
            client.options.renderDistance().set(3);
            client.options.framerateLimit().set(30);
            String address = "127.0.0.1:" + Integer.getInteger("pair.port");
            ConnectScreen.startConnecting(new TitleScreen(), client, ServerAddress.parseString(address),
                    new ServerData("Challenge test", address, ServerData.Type.LAN), false, null);
            connecting = true;
        } else if (!joined && client.player != null && client.level != null && client.screen == null
                && client.getConnection().getPlayerInfo(client.player.getUUID()) != null) {
            check(client.getSingleplayerServer() == null, "Integrated server");
            first = client.getUser().getName().equals("SreFirst");
            if (id != null) check(id.equals(client.player.getUUID()), "Changed UUID");
            id = client.player.getUUID();
            check((TMMRoles.getRole(ROLE.location()) != null) == !VARIANT.equals("g"), "Observer registration mismatch");
            check((TMMRoles.getRole(SupportMessages.ROLE.location()) != null) == (MIXED || VARIANT.equals("g")),
                    "Support registration mismatch");
            if (MIXED && last.equals("ready")) Discovery.client(ChallengeClient::note);
            write(last.equals("ready") ? "ack-ready" : "reconnected");
            if (last.endsWith("_leave")) write("reconnected-" + last);
            joined = true;
        }
    }

    private static void write(String marker) {
        try {
            Files.writeString(Path.of(marker), "ok");
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }

    static void note(String text) {
        try {
            Files.writeString(Path.of("observed.txt"), text + "\n", StandardOpenOption.CREATE, StandardOpenOption.APPEND);
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }

    static void check(boolean condition, String detail) {
        if (!condition) throw new AssertionError(detail);
    }
}
