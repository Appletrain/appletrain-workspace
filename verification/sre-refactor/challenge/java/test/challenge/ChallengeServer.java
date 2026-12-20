package test.challenge;

import com.google.gson.JsonElement;
import com.habitrain.core.api.match.MatchStage;
import com.habitrain.core.api.match.MatchStateApi;
import com.habitrain.core.api.role.v3.state.*;
import com.mojang.authlib.GameProfile;
import com.mojang.serialization.JsonOps;
import io.netty.channel.embedded.EmbeddedChannel;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.SREGameModes;
import io.wifi.starrailexpress.api.SRERole;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.*;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.event.OnGameEnd;
import io.wifi.starrailexpress.game.GameConstants;
import io.wifi.starrailexpress.game.GameUtils;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import io.wifi.starrailexpress.network.original.StoreOfferBuyPayload;
import io.wifi.starrailexpress.shop.OfferKey;
import net.fabricmc.api.DedicatedServerModInitializer;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.fabricmc.fabric.api.networking.v1.PacketSender;
import net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.fabricmc.fabric.impl.networking.RegistrationPayload;
import net.fabricmc.fabric.impl.networking.server.ServerNetworkingImpl;
import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.Connection;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.PacketFlow;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.phys.AABB;
import org.agmas.noellesroles.init.ModEffects;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.List;
import java.util.UUID;

public final class ChallengeServer implements DedicatedServerModInitializer, FabricGameTest {
    private static final UUID CONTROL = UUID.fromString("c7614534-9839-445d-bb80-9fc70f55fb14");
    static final ResourceLocation A = ResourceLocation.fromNamespaceAndPath(Discovery.observer(), "watch");
    static final ResourceLocation B = ResourceLocation.parse("probe_b:watch");
    static final String VARIANT = System.getProperty("probe.variant", "f");
    static final boolean MIXED = VARIANT.startsWith("both");
    GameTestHelper test;
    ServerLevel world;
    SREGameWorldComponent game;
    ServerPlayer first, second, third;
    int proposals, endings;
    boolean deny;
    String proposed;
    private volatile String barrier = "ready";
    private EmbeddedChannel channel;
    private ControlledMode mode;
    private long initializedAt = -1;
    private long participantsReadyAt;
    private final java.util.concurrent.atomic.AtomicInteger disconnectDeaths = new java.util.concurrent.atomic.AtomicInteger();
    private volatile boolean invalidDisconnect;
    private volatile ServerPlayer departing;
    private volatile boolean released;
    long waitOfflineUntil;
    private int deathsOnRemoval;
    private Trial trial;

    interface Trial {
        boolean advance() throws Exception;
    }

    public static void sent(com.habitrain.core.network.RoleStateSyncPayload value) {
        if (value.snapshot() || value.snapshotBegin() || value.snapshotEnd()
                || value.id() != null && value.id().getNamespace().startsWith("probe_")) {
            note("sent=" + value.id() + " rev=" + value.revision() + " snap=" + value.snapshotId());
        }
    }

    @Override public void onInitializeServer() {
        ServerLifecycleEvents.SERVER_STARTING.register(server -> server.setMotd("Role challenges"));
        ServerPlayConnectionEvents.JOIN.register((handler, sender, server) ->
                note("join=" + handler.player.getGameProfile().getName()
                        + " visible=" + (server.getPlayerList().getPlayer(handler.player.getUUID()) == handler.player)));
        // Match LifecycleGameTest.TestPlayer. Only the embedded control has no Fabric handshake.
        ServerPlayConnectionEvents.INIT.register((handler, server) -> {
            if (!CONTROL.equals(handler.player.getUUID())) return;
            var channels = List.of("world_sync", "entity_sync", "scoreboard_sync", "team_sync").stream()
                    .map(path -> ResourceLocation.fromNamespaceAndPath("cardinal-components", path)).toList();
            ServerNetworkingImpl.getAddon(handler).handle(new RegistrationPayload(RegistrationPayload.REGISTER, channels));
        });
    }

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 12000)
    public void challenge(GameTestHelper test) throws IOException {
        this.test = test;
        world = test.getLevel();
        game = SREGameWorldComponent.KEY.get(world);
        var server = world.getServer();
        server.getPlayerList().maxPlayers = 3;
        // GameTestServer does not apply a dedicated server's view-distance properties.
        // Use one prepared arena for initial join and rejoin, including the embedded control.
        server.getPlayerList().setViewDistance(3);
        server.getPlayerList().setSimulationDistance(3);
        server.setUsesAuthentication(false);
        world.getGameRules().getRule(GameRules.RULE_FALL_DAMAGE).set(false, server);
        world.getGameRules().getRule(GameRules.RULE_SPAWN_RADIUS).set(0, server);
        var area = AreasWorldComponent.KEY.get(world);
        area.mapName = "challenge";
        area.mapDisplayName = "Challenge";
        area.setRoomCount(3);
        area.setPlayArea(new AABB(-64, -64, -64, 64, 320, 64));
        for (int x = -4; x <= 11; x++) for (int z = -4; z <= 4; z++) {
            world.setBlockAndUpdate(new BlockPos(x, 80, z), Blocks.STONE.defaultBlockState());
        }
        world.setDefaultSpawnPos(new BlockPos(0, 81, 0), 0);
        for (int x = -4; x <= 4; x++) for (int z = -4; z <= 4; z++) world.getChunk(x, z);
        GameLifecycleEvents.ALLOW_STOP.register((level, id) -> {
            proposals++;
            proposed = id;
            note("proposal=" + id + " denied=" + deny);
            return !deny;
        });
        OnGameEnd.EVENT.register((level, state) -> endings++);
        io.wifi.starrailexpress.event.OnPlayerDeath.EVENT.register((player, reason) -> {
            if (!GameConstants.DeathReasons.DISCONNECT.equals(reason)) return;
            boolean main = server.isSameThread();
            int number = disconnectDeaths.incrementAndGet();
            boolean expected = released && departing != null && player == departing && barrier.equals(disconnectStep(number));
            if (!main || !expected) invalidDisconnect = true;
            note("disconnectDeath main=" + main + " number=" + number + " victim=" + expected + " step=" + barrier);
        });
        server.getConnection().startTcpServerListener(InetAddress.getByName("127.0.0.1"), Integer.getInteger("pair.port"));
        Files.writeString(Path.of("listening"), "ok");
        test.runAfterDelay(1, this::tick);
    }

    private void tick() {
        try {
            Thread.sleep(50);
            if (next()) {
                check(!invalidDisconnect && departing == null && disconnectDeaths.get() == (VARIANT.equals("g") ? 2 : 1),
                        "Missing, duplicated or misattributed disconnect death");
                if (third != null) world.getServer().getPlayerList().remove(third);
                if (channel != null) channel.finishAndReleaseAll();
                // Let both play connections leave and tick the chunk queues before GameTest stops the server.
                Files.writeString(Path.of("complete"), "ok");
                test.runAfterDelay(1, () -> awaitClients(0, 0));
                return;
            }
            test.runAfterDelay(1, this::tick);
        } catch (Exception | AssertionError | LinkageError error) {
            SRE.LOGGER.error("Challenge error at {}", barrier, error);
            note("failed=" + error);
            throw new IllegalStateException("Challenge error at " + barrier, error);
        }
    }

    private void awaitClients(int elapsed, int emptyTicks) {
        check(elapsed < 400, "Play connections did not close after the last checkpoint");
        try {
            Thread.sleep(50);
            boolean left = world.getServer().getPlayerList().getPlayerCount() == 0
                    && Files.isRegularFile(Path.of("../pair_one/passed"))
                    && Files.isRegularFile(Path.of("../pair_two/passed"));
            int quiet = left ? emptyTicks + 1 : 0;
            if (quiet < 40) {
                test.runAfterDelay(1, () -> awaitClients(elapsed + 1, quiet));
                return;
            }
            check(!invalidDisconnect && SREGameWorldComponent.KEY.get(world).getGameStatus()
                    == SREGameWorldComponent.GameStatus.INACTIVE, "Unexpected death or active game at shutdown");
            note("emptyTicks=" + quiet);
            Files.writeString(Path.of("passed"), "ok");
            test.succeed();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted during disconnect", e);
        } catch (java.io.IOException e) {
            throw new java.io.UncheckedIOException(e);
        }
    }

    private boolean next() throws Exception {
        for (String folder : List.of("pair_one", "pair_two")) {
            if (!Files.exists(Path.of("..", folder, "ack-" + barrier))) return false;
        }
        var server = world.getServer();
        var players = server.getPlayerList();
        first = players.getPlayerByName("SreFirst");
        second = players.getPlayerByName("SreSecond");
        if (departing != null && !released) {
            // Both clients have observed the live link. Only now may the first client close it.
            check(first == departing && second != null, "Disconnect before both clients acknowledged " + barrier);
            if (trial instanceof SupportTrial) {
                check(SupportTrial.value(barrier.startsWith("g_reverse_") ? second : first) == 1,
                        "Support expired before disconnect");
            }
            note("armed=" + barrier);
            released = true;
            Files.writeString(Path.of("armed-" + barrier), "ok");
        }
        if (trial instanceof SupportTrial && departing != null && released) {
            // Start the five offline ticks only once the old entity leaves the player list.
            // Netty's disconnect action can still be queued for the main thread at this point.
            if (first != null) {
                check(first == departing && waitOfflineUntil == 0, "Rejoined before offline checks");
            } else if (waitOfflineUntil == 0) {
                deathsOnRemoval = disconnectDeaths.get();
                waitOfflineUntil = now() + 5;
            }
        }
        if (VARIANT.equals("f_return") && first == null && departing != null && disconnectDeaths.get() == 1
                && trial instanceof ObserverTrial observer && observer.quickReturn(departing, second)) {
            waitOfflineUntil = now();
        }
        if (waitOfflineUntil > 0 && first == null && now() >= waitOfflineUntil) {
            int expected = barrier.equals("g_reverse_target_leave") ? 2 : 1;
            check(!invalidDisconnect && disconnectDeaths.get() == expected,
                    "Invalid disconnect death count or owner at " + barrier + ", count=" + disconnectDeaths.get());
            if (trial instanceof SupportTrial) {
                check(now() == waitOfflineUntil && deathsOnRemoval >= expected - 1 && deathsOnRemoval <= expected,
                        "Invalid support offline interval");
                note("departed=" + expected + " pre=" + deathsOnRemoval + " elapsed="
                        + (now() - waitOfflineUntil + 5) + " post=" + disconnectDeaths.get());
            }
            departing = null;
            released = false;
            note("ownerOffline=true t=" + now() + " deadline=" + waitOfflineUntil);
            Files.writeString(Path.of("offline-" + barrier), "ok");
            waitOfflineUntil = 0;
        }
        if (first == null || second == null) return false;
        if (third == null) {
            var profile = new GameProfile(CONTROL, "SreThird");
            var cookie = CommonListenerCookie.createInitial(profile, false);
            third = new ServerPlayer(server, world, profile, cookie.clientInformation());
            var connection = new Connection(PacketFlow.SERVERBOUND);
            channel = new EmbeddedChannel(connection);
            players.placeNewPlayer(connection, third, cookie);
            check((TMMRoles.getRole(A) != null) == !VARIANT.equals("g"), "Unexpected A registration");
            check((TMMRoles.getRole(B) != null) == (MIXED || VARIANT.equals("g")), "Unexpected B registration");
            note("stateHost=" + (com.habitrain.core.role.state.RuntimeRoleServer.INSTANCE.server() == server)
                    + " stateChannel=" + ServerPlayNetworking.canSend(first,
                            com.habitrain.core.network.RoleStateSyncPayload.TYPE));
            note("variant=" + VARIANT + " a=" + (TMMRoles.getRole(A) != null) + " b=" + (TMMRoles.getRole(B) != null));
            if (MIXED) Discovery.common(ChallengeServer::note);
            // Let vanilla join protection expire before attempts to veto and apply ordinary damage.
            participantsReadyAt = now() + (VARIANT.equals("g") || MIXED ? 80 : 0);
            trial = VARIANT.equals("g") ? new SupportTrial(this) : new ObserverTrial(this);
        }
        check(players.getPlayer(CONTROL) == third, "Embedded control left");
        if (now() < participantsReadyAt) return false;
        if (initializedAt >= 0) {
            check(MatchStateApi.stage(world) == MatchStage.RUNNING, "Core did not confirm active game");
            initializedAt = -1;
        }
        return trial.advance();
    }

    private static String disconnectStep(int number) {
        if (!VARIANT.equals("g")) return number == 1 ? "leave" : "";
        return switch (number) {
            case 1 -> "g_owner_leave";
            case 2 -> "g_reverse_target_leave";
            default -> "";
        };
    }

    void send(String name) {
        note("step=" + name + " t=" + now());
        barrier = name;
        if (name.equals(disconnectStep(disconnectDeaths.get() + 1))) departing = first;
        var signal = Component.literal("challenge/" + name);
        first.sendSystemMessage(signal);
        second.sendSystemMessage(signal);
    }

    long now() { return world.getGameTime(); }

    final class ControlledMode extends SREMurderGameMode {
        private final SRERole left, right;
        ControlledMode(SRERole left, SRERole right) {
            super(SREGameModes.MURDER_ID, 12000, 3);
            this.left = left;
            this.right = right;
        }

        @Override public void beforeInitializeGame(ServerLevel l, SREGameWorldComponent g, List<ServerPlayer> p) {}
        @Override public void initializeGame(ServerLevel l, SREGameWorldComponent g, List<ServerPlayer> p) {
            g.addRole(first, left, false);
            g.addRole(second, right, false);
            g.addRole(third, TMMRoles.CIVILIAN, false);
        }

        @Override public void tickServerGameLoop(ServerLevel l, SREGameWorldComponent g) {}
        void evaluate() { super.tickServerGameLoop(world, game); }
    }

    void evaluate() { mode.evaluate(); }

    void start(SRERole left, SRERole right) {
        var roster = List.of(first, second, third);
        for (var p : roster) {
            p.teleportTo(p == first ? 0.5 : p == second ? 2.5 : 4.5, 81, 0.5);
            p.setGameMode(GameType.ADVENTURE);
            p.setHealth(p.getMaxHealth());
            p.fallDistance = 0;
        }
        mode = new ControlledMode(left, right);
        GameUtils.setForcedReadyPlayers(roster.stream().map(ServerPlayer::getUUID).toList());
        GameUtils.trueStartGame(world, mode, 12000);
        GameUtils.initializeGame(world);
        check(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE, "Failed to enter active round");
        initializedAt = now();
        check(game.getRole(first) == left && game.getRole(second) == right, "Wrong assigned role");
        game.enableSkillsAndSync();
        game.syncRoles();
        for (var p : roster) {
            p.removeEffect(ModEffects.SAFE_TIME);
            // This test has no countdown. Check the opening lock before advancing to normal play.
            if (p == first && left.identifier().equals(A) && p.hasEffect(ModEffects.SKILL_BANED)) {
                check(!skill(first, second), "Opening skill ban ignored");
                note("opening restriction rejected cast");
            }
            p.removeEffect(ModEffects.SKILL_BANED);
            shop(p).initializeBalance(2000);
        }
    }

    void finish() {
        GameUtils.finalizeGame(world);
        check(game.getGameStatus() == SREGameWorldComponent.GameStatus.INACTIVE, "Not closed");
    }

    void kill(ServerPlayer p) {
        GameUtils.forceKillPlayer(p, false, null, GameConstants.DeathReasons.GENERIC);
        check(GameUtils.isPlayerEliminated(p), "Elimination did not complete");
    }

    static SREPlayerShopComponent shop(ServerPlayer p) { return SREPlayerShopComponent.KEY.get(p); }

    private record Buyer(ServerPlayer player) implements ServerPlayNetworking.Context {
        @Override public MinecraftServer server() { return player.serverLevel().getServer(); }
        @Override public PacketSender responseSender() { return ServerPlayNetworking.getSender(player); }
    }

    void buy(ServerPlayer p, ResourceLocation role, String id, int price, int debit) {
        var shop = shop(p);
        int before = shop.balance;
        var tag = new CompoundTag();
        shop.writeToSyncNbt(tag, p.registryAccess());
        check(tag.hasUUID("OfferTicket"), "No quote for " + id);
        var request = new StoreOfferBuyPayload(new OfferKey(role, id), price, tag.getUUID("OfferTicket"));
        StoreOfferBuyPayload.receive(request, new Buyer(p));
        note("buy=" + role + "/" + id + " price=" + price + " balance=" + before + "->" + shop.balance);
        check(shop.balance == before - debit, "Wrong debit " + id);
    }

    static boolean skill(ServerPlayer actor, ServerPlayer target) {
        return RoleSkill.beginUseWithTarget(actor, target.getUUID());
    }

    static JsonElement slot(ServerPlayer player, String name) {
        var slot = RoleStateApi.instance().specs().stream().filter(s -> s.id().toString().equals(name))
                .findFirst().orElseThrow();
        return encode(slot, player);
    }

    private static <T> JsonElement encode(RoleStateSpec<T> spec, ServerPlayer player) {
        var key = new RoleStateKey<>(spec.id(), spec.role(), spec.type());
        var value = RoleStateApi.instance().get(key, player);
        return spec.codec().encodeStart(JsonOps.INSTANCE, value).getOrThrow();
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
