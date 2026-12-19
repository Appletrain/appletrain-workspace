package test;

import com.habitrain.vanillaoverride.event.VanillaOverrideSounds;
import com.habitrain.vanillaoverride.net.RedNavyMusicPayload;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.role.RoleClient;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerAFKComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.game.GameUtils;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.minecraft.client.Minecraft;
import net.minecraft.client.resources.sounds.SoundInstance;
import net.minecraft.client.sounds.SoundEventListener;
import net.minecraft.world.level.GameType;
import net.minecraft.world.phys.AABB;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.concurrent.CompletableFuture;

/** Test-only integrated server. Observe the real controller, including S2C stop and disconnect. */
final class MusicPlayback {
    private final boolean stream = "stream".equals(System.getProperty("perf.music"));
    private final StringBuilder rows = new StringBuilder("cycle,event,uptime_ms,direct_bytes,plays\n");
    private final BufferPoolMXBean direct = ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class).stream()
            .filter(pool -> "direct".equals(pool.getName())).findFirst().orElseThrow();
    private enum State { START, REQUESTED, PLAYING, RELOADING, STOPPING, BETWEEN, DISCONNECTED }
    private State state = State.START;
    private CompletableFuture<?> pending;
    private int cycle = 1, plays, previousPlays;
    private long since;
    private SoundInstance track;
    private final SoundEventListener observer = (sound, event, range) -> {
        if (sound.getLocation().equals(VanillaOverrideSounds.RED_NAVY.getLocation())) {
            if (!sound.isLooping() || sound.getSound().shouldStream() != stream) {
                throw new AssertionError("Red Navy sound mode mismatch");
            }
            plays++;
            track = sound;
        }
    };

    MusicPlayback(Minecraft client) {
        client.getSoundManager().addListener(observer);
        GameLifecycleEvents.ALLOW_GAME_END.register((level, winner, loose) -> false);
        var server = client.getSingleplayerServer();
        pending = server.submit(() -> {
            var world = server.overworld();
            var player = world.players().getFirst();
            var area = AreasWorldComponent.KEY.get(world);
            area.mapName = "perf";
            area.mapDisplayName = "Perf";
            player.setGameMode(GameType.ADVENTURE);
            area.setRoomCount(1);
            area.setPlayArea(new AABB(-512, -100, -512, 512, 512, 512));
            var spawn = player.position();
            GameUtils.setForcedReadyPlayers(List.of(player.getUUID()));
            GameUtils.trueStartGame(world, new SREMurderGameMode(SRE.id("perf"), 24000, 1), 24000);
            GameUtils.initializeGame(world);
            player.teleportTo(spawn.x, spawn.y, spawn.z);
            area.setPlayArea(player.getBoundingBox().inflate(100));
            SREPlayerAFKComponent.KEY.get(player).updateActivity();
            if (SREGameWorldComponent.KEY.get(world).getGameStatus() != SREGameWorldComponent.GameStatus.ACTIVE) {
                throw new AssertionError("Music fixture failed to start a round");
            }
        });
        mark("start");
    }

    private void mark(String event) {
        since = System.nanoTime();
        rows.append(cycle).append(',').append(event).append(',').append(ManagementFactory.getRuntimeMXBean().getUptime())
                .append(',').append(direct.getMemoryUsed()).append(',').append(plays).append('\n');
        System.out.println("[MusicPlayback] cycle=" + cycle + " event=" + event + " plays=" + plays);
    }

    private void request(Minecraft client, boolean active) {
        previousPlays = plays;
        var server = client.getSingleplayerServer();
        pending = server.submit(() -> {
            var player = server.getPlayerList().getPlayers().getFirst();
            SREPlayerAFKComponent.KEY.get(player).updateActivity();
            ServerPlayNetworking.send(player, new RedNavyMusicPayload(active));
        });
        state = active ? State.REQUESTED : State.STOPPING;
        mark(active ? "requested" : "stop");
    }

    boolean tick(Minecraft client) {
        long elapsed = (System.nanoTime() - since) / 1_000_000;
        if (state != State.PLAYING && elapsed > 60000) throw new AssertionError("Music timeout at " + state);
        if (!pending.isDone()) return false;
        pending.join();
        boolean active = track != null && client.getSoundManager().isActive(track);
        switch (state) {
            case START -> {
                if (RoleClient.game() != null && RoleClient.game().isRunning() && elapsed >= 1000) request(client, true);
            }
            case REQUESTED, RELOADING -> {
                if (plays > previousPlays && active) {
                    mark(state == State.RELOADING ? "reloaded" : "active");
                    state = State.PLAYING;
                }
            }
            case PLAYING -> {
                if (!active || plays != previousPlays + 1) throw new AssertionError("Interrupted or duplicate music");
                if (cycle == 1 && elapsed < 157000 || elapsed < 2000) return false;
                if (cycle == 5 && plays == 5) {
                    previousPlays = plays;
                    mark("reload");
                    pending = client.reloadResourcePacks();
                    state = State.RELOADING;
                } else if (cycle == 10) {
                    mark("disconnect");
                    state = State.DISCONNECTED;
                    client.level.disconnect();
                    client.disconnect();
                } else request(client, false);
            }
            case STOPPING -> {
                if (!active) {
                    mark("stopped");
                    state = State.BETWEEN;
                }
            }
            case BETWEEN -> {
                if (active || plays != previousPlays) throw new AssertionError("Music restarted after stop");
                if (elapsed >= 1000) {
                    cycle++;
                    request(client, true);
                }
            }
            case DISCONNECTED -> {
                if (client.level == null && !active && elapsed >= 1000) {
                    mark("disconnected");
                    client.getSoundManager().removeListener(observer);
                    try {
                        Files.writeString(Path.of("music.csv"), rows);
                    } catch (IOException e) {
                        throw new UncheckedIOException(e);
                    }
                    return true;
                }
            }
        }
        return false;
    }
}
