package test;

import com.habitrain.core.client.title.HabiBootSession;
import com.habitrain.core.client.title.HabiWorldEntrySession;
import com.habitrain.core.scene.client.SceneAssetCache;
import com.habitrain.core.scene.client.SceneRenderRuntime;
import net.exmo.sre.loading.StarRailExpressTitleScreen;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.rendering.v1.WorldRenderEvents;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.core.registries.Registries;
import net.minecraft.world.Difficulty;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;

/** Measures the interactive title phase and an isolated, seeded integrated world. */
public final class ClientTimingProbe implements ClientModInitializer {
    private static final boolean RESTART = Boolean.getBoolean("perf.restart");
    private final StringBuilder events = new StringBuilder("stage,uptime_ms,decoded_bytes,mesh_estimate_bytes\n");
    private boolean opening, rendered, completed, boarding;
    private Class<?> screenType;
    private SceneRotation rotation;
    private MusicPlayback music;

    @Override public void onInitializeClient() {
        mark("clientInit");
        WorldRenderEvents.END.register(context -> {
            if (rotation != null) rotation.frame();
            if (opening && !rendered) {
                rendered = true;
                mark("firstWorldRender");
            }
        });
        ClientTickEvents.END_CLIENT_TICK.register(this::tick);
    }

    private void mark(String name) {
        events.append(name).append(',').append(ManagementFactory.getRuntimeMXBean().getUptime()).append(',')
                .append(opening ? SceneAssetCache.getInstance().decodedCacheBytes() : 0).append(',')
                .append(opening ? SceneRenderRuntime.getInstance().totalMeshBytes() : 0).append('\n');
    }

    private void tick(Minecraft client) {
        if (completed) return;
        if (ManagementFactory.getRuntimeMXBean().getUptime() > (music == null ? 240000 : 480000)) throw new AssertionError("Client probe timed out: " + events);
        if (music != null) {
            if (music.tick(client)) finish(client);
            return;
        }
        if (!client.isGameLoadFinished() || client.getOverlay() != null) return;
        if (client.screen != null && screenType != client.screen.getClass()) {
            screenType = client.screen.getClass();
            System.out.println("[ClientTiming] screen=" + screenType.getSimpleName());
        }
        if (!opening) {
            if (!(client.screen instanceof StarRailExpressTitleScreen)) return;
            var boot = HabiBootSession.getInstance();
            if (boot.isReadyStandby() && !boarding) {
                mark("titleReady");
                boarding = boot.triggerBoarding();
            }
            if (!boot.isStationInteractive()) return;
            mark("menuInteractive");
            client.options.pauseOnLostFocus = false;
            client.options.renderDistance().set(3);
            client.options.simulationDistance().set(5);
            var settings = new LevelSettings("Perf", GameType.CREATIVE, false, Difficulty.PEACEFUL, true,
                    new GameRules(), WorldDataConfiguration.DEFAULT);
            String world = RESTART ? "PerfRestart" : "Perf";
            if (Files.exists(client.getLevelSource().getLevelPath(world))) throw new AssertionError("Expected fresh world");
            mark("openLocal");
            opening = true;
            client.createWorldOpenFlows().createFreshLevel(world, settings, new WorldOptions(123, false, false),
                    registries -> registries.registryOrThrow(Registries.WORLD_PRESET).getOrThrow(WorldPresets.FLAT)
                            .createWorldDimensions(), new TitleScreen());
        } else if (rendered && client.level != null && client.player != null && client.screen == null
                && !HabiWorldEntrySession.getInstance().isActive()) {
            if (rotation == null) {
                mark("entryInteractive");
                if (System.getProperty("perf.music") != null) {
                    music = new MusicPlayback(client);
                    return;
                }
                if (Boolean.getBoolean("perf.scenes")) rotation = new SceneRotation();
            }
            if (rotation != null && !rotation.tick(client)) return;
            finish(client);
        }
    }

    private void finish(Minecraft client) {
        completed = true;
        try {
            Files.writeString(Path.of(RESTART ? "restart.csv" : "stages.csv"), events);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        client.stop();
    }
}
