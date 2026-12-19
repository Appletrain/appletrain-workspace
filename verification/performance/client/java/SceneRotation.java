package test;

import com.habitrain.core.api.scene.asset.SceneAssetCodec;
import com.habitrain.core.api.scene.asset.SceneAssetDescriptor;
import com.habitrain.core.api.scene.asset.SceneRegistryFingerprint;
import com.habitrain.core.api.scene.model.SceneBounds;
import com.habitrain.core.api.scene.model.SceneLoopSettings;
import com.habitrain.core.api.scene.model.SceneProfile;
import com.habitrain.core.api.scene.model.SceneRenderSettings;
import com.habitrain.core.api.scene.model.SceneRuntimeState;
import com.habitrain.core.scene.client.SceneAssetCache;
import com.habitrain.core.scene.client.SceneRenderRuntime;
import net.minecraft.client.Minecraft;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CompletableFuture;

/** Reproducible local load. Use the normal .hscene decoder, quotas, build scheduler and render thread. */
final class SceneRotation {
    private static final SceneBounds BOUNDS = new SceneBounds(0, 0, 0, 511, 63, 95);
    private final SceneRenderRuntime runtime = SceneRenderRuntime.getInstance();
    private final SceneAssetCache cache = SceneAssetCache.getInstance();
    private final CompletableFuture<List<SceneAssetDescriptor>> fixtures;
    private final StringBuilder rows = new StringBuilder("visit,load_ms,decoded_bytes,mesh_estimate_bytes,decode_hits,uploaded_bytes,frames,frame_p99_ms\n");
    private final long[] frames = new long[8192];
    private int visit, hits, frameCount, readyTicks;
    private long started, readyAt, lastFrame, uploadStart;

    SceneRotation() {
        String fingerprint = SceneRegistryFingerprint.calculate();
        fixtures = CompletableFuture.supplyAsync(() -> {
            try {
                var descriptors = new ArrayList<SceneAssetDescriptor>();
                Path root = Files.createDirectories(Path.of("habitrain_scene_cache"));
                for (int n = 0; n < 18; n++) {
                    var asset = asset(n, fingerprint);
                    byte[] encoded = SceneAssetCodec.encode(asset);
                    String hash = SceneAssetCodec.calculateSha256(encoded);
                    Files.write(root.resolve(hash + ".hscene"), encoded);
                    descriptors.add(new SceneAssetDescriptor(hash, SceneAssetCodec.estimateUncompressedSize(asset),
                            encoded.length, asset.sections.size(), asset.dataVersion, asset.fingerprint, 1));
                }
                if (descriptors.stream().map(SceneAssetDescriptor::sha256).distinct().count() != 18) {
                    throw new AssertionError("Expected distinct scene fixtures");
                }
                return descriptors;
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        });
    }

    private static SceneAssetCodec.AssetData asset(int n, String fingerprint) {
        var sections = new ArrayList<SceneAssetCodec.SectionData>();
        byte[] light = new byte[2048];
        Arrays.fill(light, (byte) 0xff);
        var palette = List.of("minecraft:air", "minecraft:stone_bricks", "minecraft:blue_stained_glass");
        for (int x = 0; x < 32; x++) for (int y = 0; y < 4; y++) for (int z = 0; z < 6; z++) {
            short[] indices = new short[4096];
            // Spaced solid and translucent blocks, with a distinct marker in each backdrop.
            for (int i = 0; i < 48; i++) indices[2 * (i % 8) + (i / 8) * 32] = (short) (i % 5 == 0 ? 2 : 1);
            indices[256 + n] = 1;
            sections.add(new SceneAssetCodec.SectionData(x, y, z, palette, indices, light.clone(), light.clone()));
        }
        return new SceneAssetCodec.AssetData(3955, "minecraft:overworld", BOUNDS, fingerprint, sections);
    }

    void frame() {
        if (started == 0) return;
        long now = System.nanoTime();
        if (frameCount < frames.length) frames[frameCount++] = now - lastFrame;
        lastFrame = now;
    }

    boolean tick(Minecraft client) {
        if (!fixtures.isDone()) return false;
        if (started == 0) {
            var states = new ArrayList<SceneRuntimeState>();
            var pos = client.player.blockPosition();
            hits = frameCount = readyTicks = 0;
            uploadStart = runtime.getRenderTelemetry().totalUploadedBytes();
            started = lastFrame = System.nanoTime();
            for (int background = 0; background < 3; background++) {
                int index = (visit % 6) * 3 + background;
                var descriptor = fixtures.join().get(index);
                String key = "perf_" + index;
                if (cache.getFromMemory(descriptor.sha256()) != null) hits++;
                runtime.acceptManifest(key, descriptor);
                SceneProfile profile = SceneProfile.createDefault();
                profile.setEnabled(true);
                profile.setDimension("minecraft:overworld");
                profile.setSourceBounds(BOUNDS);
                profile.setDisplayOrigin(pos.getX() - 128, pos.getY() - 16, pos.getZ() + 12 + 32 * background);
                profile.setDirection(-1, 0, 0);
                profile.setSpeedBlocksPerSecond(1.2 + background * 0.4);
                profile.setLoop(new SceneLoopSettings(true, 512.0, 2));
                profile.setRender(new SceneRenderSettings(384.0, true));
                states.add(new SceneRuntimeState(true, client.level.getGameTime(), visit * 3 + background + 1,
                        key, descriptor.sha256(), profile));
            }
            runtime.updateRuntimeState(states.getFirst());
            runtime.updateAdditionalRuntimeStates(states.subList(1, 3));
            return false;
        }
        if (!runtime.isRuntimeMeshReady() || !runtime.activeCpuBuildAssetHashes().isEmpty()) {
            readyTicks = 0;
            return false;
        }
        if (readyTicks == 0) readyAt = System.nanoTime();
        if (++readyTicks < 10 || frameCount < 20) return false;
        Arrays.sort(frames, 0, frameCount);
        long bytes = runtime.getRenderTelemetry().totalUploadedBytes() - uploadStart;
        if (bytes <= 0 || runtime.totalMeshBytes() <= 0 || cache.decodedCacheBytes() <= 0) {
            throw new AssertionError("Missing scene upload, mesh or decoded data");
        }
        rows.append(visit + 1).append(',').append((readyAt - started) / 1e6).append(',')
                .append(cache.decodedCacheBytes()).append(',').append(runtime.totalMeshBytes()).append(',')
                .append(hits).append(',').append(bytes).append(',').append(frameCount).append(',')
                .append(frames[(int) Math.ceil(frameCount * .99) - 1] / 1e6).append('\n');
        started = 0;
        if (++visit < 7) return false;
        runtime.updateRuntimeState(SceneRuntimeState.INACTIVE);
        runtime.updateAdditionalRuntimeStates(List.of());
        try {
            Files.writeString(Path.of("scenes.csv"), rows);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        return true;
    }
}
