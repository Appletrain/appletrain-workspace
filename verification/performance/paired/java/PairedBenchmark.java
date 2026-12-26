package io.wifi.starrailexpress.game;

import com.mojang.authlib.GameProfile;
import io.netty.util.ReferenceCountUtil;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerAFKComponent;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.event.OnGameTrueStarted;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import net.exmo.sre.mod_whitelist.server.network.ModWhitelistTimeoutTracker;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.event.Event;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.GameType;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.InetAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.locks.LockSupport;

/** Local, disposable GameTest only. The optional real client occupies slot zero. */
public final class PairedBenchmark implements FabricGameTest {
    private final int size = Integer.getInteger("perf.players");
    private final boolean linked = Integer.getInteger("perf.port") != null;
    private final boolean steadyPace = Boolean.getBoolean("appletrain.perf.steadyPace");
    private final List<ServerPlayer> actors = new ArrayList<>();
    private boolean started;
    private int step;
    private long last;
    private long transitionMs, transitionStart, listenersNs;

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 24000)
    public void active(GameTestHelper helper) throws IOException {
        test.LoadedMods.check();
        var world = helper.getLevel();
        var server = world.getServer();
        GameLifecycleEvents.ALLOW_GAME_END.register((level, winner, loose) -> !started);
        var begin = ResourceLocation.parse("appletrain_perf:transition_begin");
        var end = ResourceLocation.parse("appletrain_perf:transition_end");
        OnGameTrueStarted.EVENT.addPhaseOrdering(begin, Event.DEFAULT_PHASE);
        OnGameTrueStarted.EVENT.addPhaseOrdering(Event.DEFAULT_PHASE, end);
        OnGameTrueStarted.EVENT.register(begin, level -> {
            transitionMs = System.currentTimeMillis();
            transitionStart = System.nanoTime();
        });
        OnGameTrueStarted.EVENT.register(end, level -> listenersNs = System.nanoTime() - transitionStart);
        world.getGameRules().getRule(GameRules.RULE_FALL_DAMAGE).set(false, server);
        server.getPlayerList().maxPlayers = size;
        if (linked) {
            server.setUsesAuthentication(false);
            server.getConnection().startTcpServerListener(InetAddress.getByName("127.0.0.1"), Integer.getInteger("perf.port"));
            Files.writeString(Path.of("listening"), "ok");
        }
        // Pace accelerated GameTest only after the vanilla timer and probe, never sleep inside its MSPT.
        var pace = ResourceLocation.parse("appletrain_perf:pace");
        ServerTickEvents.END_SERVER_TICK.addPhaseOrdering(ResourceLocation.parse("appletrain_perf:after"), pace);
        ServerTickEvents.END_SERVER_TICK.register(pace, s -> {
            // Networking and pending tasks can unpark the test thread early. In
            // diagnostic mode keep waiting until the deadline, outside MSPT.
            long deadline = last + 50_000_000L;
            long wait;
            while ((wait = deadline - System.nanoTime()) > 0) {
                LockSupport.parkNanos(wait);
                if (!steadyPace || Thread.currentThread().isInterrupted()) break;
            }
            last = System.nanoTime();
        });
        tick(helper);
    }

    private void start(ServerLevel world) {
        if (linked) actors.add(world.players().getFirst());
        for (int i = actors.size(); i < size; i++) {
            String name = "PerfBot" + i;
            var id = UUID.nameUUIDFromBytes(name.getBytes(StandardCharsets.US_ASCII));
            var bot = new TestPlayer(world, CommonListenerCookie.createInitial(new GameProfile(id, name), false));
            // EmbeddedChannel actors have no client to report a mod list. Never touch the TCP client.
            ModWhitelistTimeoutTracker.clearTimeout(bot.getUUID());
            actors.add(bot);
        }
        started = true;
        var areas = AreasWorldComponent.KEY.get(world);
        areas.setRoomCount(40);
        for (var actor : actors) actor.setGameMode(GameType.ADVENTURE);
        GameUtils.setForcedReadyPlayers(actors.stream().map(ServerPlayer::getUUID).toList());
        var mode = new SREMurderGameMode(SRE.id("perf_pair"), 24000, 1) {
            @Override public void initializeGame(ServerLevel level, SREGameWorldComponent game, List<ServerPlayer> players) {
                game.clearRoleMap(false);
                for (int i = 0; i < size; i++)
                    game.addRole(actors.get(i), i % 4 == 0 ? TMMRoles.KILLER : TMMRoles.CIVILIAN, false);
            }
        };
        GameUtils.trueStartGame(world, mode, 24000);
        GameUtils.initializeGame(world);
        for (int i = 0; i < size; i++) {
            var actor = actors.get(i);
            actor.teleportTo(world, 1.5 + 2 * (i % 8), -60, 1.5 + 2 * (i / 8), 0, 0);
        }
        areas.setPlayArea(actors.getFirst().getBoundingBox().inflate(100, 30, 100));
    }

    private static boolean captured(Path root) {
        Path folder = root.resolve("appletrain-perf");
        if (!Files.isDirectory(folder)) return false;
        try (var paths = Files.list(folder)) {
            return paths.anyMatch(p -> p.toString().endsWith(".json"));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private void tick(GameTestHelper helper) {
        var world = helper.getLevel();
        var server = world.getServer();
        if (!started && (!linked || Files.exists(Path.of("../client/ready")))) start(world);
        if (started) {
            var game = SREGameWorldComponent.KEY.get(world);
            helper.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE, "Round ended");
            helper.assertTrue(server.getPlayerList().getPlayerCount() == size, "Roster changed");
            for (int i = 0; i < size; i++) {
                var actor = actors.get(i);
                helper.assertTrue(actor.isAlive() && !actor.isSpectator() &&
                        game.getRole(actor) == (i % 4 == 0 ? TMMRoles.KILLER : TMMRoles.CIVILIAN), "Actor changed");
                if (step % 100 == i) SREPlayerAFKComponent.KEY.get(actor).updateActivity();
                if (actor instanceof TestPlayer bot) {
                    bot.channel.runPendingTasks();
                    Object packet;
                    while ((packet = bot.channel.readOutbound()) != null) ReferenceCountUtil.release(packet);
                }
            }
            if (++step == 40) {
                server.getCommands().performPrefixedCommand(server.createCommandSourceStack(),
                        "trainperf " + Integer.getInteger("perf.warmup") + " " + Integer.getInteger("perf.seconds"));
            }
            if (step % 10 == 0 && captured(Path.of(".")) && (!linked || captured(Path.of("../client")))) {
                started = false;
                GameUtils.finalizeGame(world);
                for (var actor : actors) if (actor instanceof TestPlayer bot) bot.close();
                try {
                    Files.writeString(Path.of("passed"), "ok");
                    if (transitionMs != 0) {
                        Files.writeString(Path.of("transition.json"),
                                "{\"epochMs\":" + transitionMs + ",\"listenersNs\":" + listenersNs + "}");
                    }
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
                helper.succeed();
                return;
            }
        }
        helper.runAfterDelay(1, () -> tick(helper));
    }
}
