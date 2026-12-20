package io.wifi.starrailexpress.game;

import com.habitrain.core.api.scene.asset.SceneAssetCodec;
import com.habitrain.core.api.scene.model.SceneBounds;
import com.habitrain.core.config.MenuGateService;
import com.habitrain.core.scene.network.SceneAssetBuildProgressS2C;
import com.habitrain.core.scene.network.SceneStagingOfferS2C;
import com.habitrain.core.scene.server.SceneAssetStore;
import com.habitrain.core.scene.server.SceneCaptureService;
import com.habitrain.core.scene.server.SceneSelectionSessionManager;
import com.habitrain.core.scene.server.SceneStagingService;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.network.protocol.common.ClientboundCustomPayloadPacket;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.players.ServerOpListEntry;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.List;

/** Capture both construction stages from a real disposable ServerLevel. Never promote a staged asset. */
public final class SceneCorpusGameTest implements FabricGameTest {
    private static final List<String> STAGES = List.of("open_platform", "station_hall");
    private static final int WIDTH = 96, DEPTH = 80;

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 1200)
    public void captureStation(GameTestHelper helper) throws IOException {
        Files.createDirectory(Path.of("samples"));
        Files.createDirectory(Path.of("staged"));
        var world = helper.getLevel();
        BlockPos base = helper.absolutePos(BlockPos.ZERO);
        BlockPos origin = new BlockPos(base.getX() & ~15, 146, base.getZ() & ~15);
        // A weathered platform with four parallel tracks, sleepers, safety stripes and benches.
        var random = RandomSource.create(20261220L);
        var pavers = List.of(Blocks.STONE_BRICKS, Blocks.CRACKED_STONE_BRICKS, Blocks.ANDESITE,
                Blocks.POLISHED_ANDESITE, Blocks.TUFF);
        for (int x = 0; x < WIDTH; x++) {
            for (int z = 0; z < DEPTH; z++) {
                int lane = z % 20;
                boolean track = lane >= 5 && lane <= 11;
                Block paving = track ? Blocks.COBBLESTONE : pavers.get(random.nextInt(pavers.size()));
                place(world, origin, x, 0, z, paving);
                if (!track) {
                    place(world, origin, x, 1, z, lane == 4 || lane == 12 ? Blocks.YELLOW_CONCRETE : paving);
                } else if (lane == 6 || lane == 10 || x % 3 == 0) {
                    place(world, origin, x, 1, z, lane == 6 || lane == 10 ? Blocks.IRON_BLOCK : Blocks.DARK_OAK_LOG);
                }
                if (lane == 16 && x % 16 >= 4 && x % 16 <= 9) place(world, origin, x, 2, z, Blocks.OAK_STAIRS);
            }
        }
        new Capture(helper, origin).begin();
    }

    private static void place(ServerLevel world, BlockPos origin, int x, int y, int z, Block block) {
        world.setBlock(origin.offset(x, y, z), block.defaultBlockState(), Block.UPDATE_CLIENTS);
    }

    private static void addHall(ServerLevel world, BlockPos origin) {
        for (int x = 8; x < WIDTH - 8; x++) {
            for (int z = 1; z < DEPTH - 1; z++) {
                boolean truss = x % 12 == 0;
                if (truss && z % 20 == 2) {
                    for (int y = 2; y < 10; y++) place(world, origin, x, y, z, Blocks.POLISHED_BASALT);
                }
                if (truss && z % 10 == 4) place(world, origin, x, 9, z, Blocks.SEA_LANTERN);
                place(world, origin, x, 10, z, truss ? Blocks.CUT_COPPER
                        : z % 10 < 4 ? Blocks.GLASS : Blocks.DEEPSLATE_TILES);
                if (z == 1 || z == DEPTH - 2) {
                    for (int y = 2; y < 10; y++) {
                        place(world, origin, x, y, z, y < 4 || truss ? Blocks.BRICKS : Blocks.LIGHT_BLUE_STAINED_GLASS);
                    }
                }
            }
        }
    }

    private static final class Capture {
        final GameTestHelper helper;
        final ServerLevel world;
        final BlockPos origin;
        final SceneBounds bounds;
        final LifecycleGameTest.TestPlayer player;
        final StringBuilder manifest = new StringBuilder("name,sections,nonAir,v3Bytes,v3Sha256,v2Bytes,v2Sha256\n");
        int stage;
        int waited;

        Capture(GameTestHelper helper, BlockPos origin) {
            this.helper = helper;
            this.origin = origin;
            world = helper.getLevel();
            bounds = SceneBounds.fromPoints(origin, origin.offset(WIDTH - 1, 11, DEPTH - 1));
            player = new LifecycleGameTest.TestPlayer(world, "scene_capture");
        }

        void begin() {
            world.getServer().getPlayerList().getOps().add(new ServerOpListEntry(player.getGameProfile(), 2, false));
            MenuGateService.add(player.getGameProfile().getName(), player.getUUID().toString());
            helper.runAfterDelay(20, this::advance);
        }

        void advance() {
            try {
                String name = STAGES.get(stage);
                if (waited++ == 0) {
                    helper.assertTrue(SceneCaptureService.getInstance().requestCapture(world, name, bounds, player),
                            "Capture rejected for " + name);
                }
                player.channel.runPendingTasks();
                player.channel.flushOutbound();
                for (var message : player.channel.outboundMessages()) {
                    if (!(message instanceof ClientboundCustomPayloadPacket packet)) continue;
                    if (packet.payload() instanceof SceneAssetBuildProgressS2C progress
                            && progress.mapKey().equals(name) && progress.isFailed()) {
                        helper.fail(progress.statusMessage());
                    }
                    if (packet.payload() instanceof SceneStagingOfferS2C offer && name.equals(offer.mapKey())) {
                        export(offer);
                        if (++stage == STAGES.size()) {
                            Files.createDirectories(Path.of("reports"));
                            Files.writeString(Path.of("reports/capture.csv"), manifest, StandardOpenOption.CREATE_NEW);
                            close();
                            // Let the server drain chunk generation after player and capture tickets are released.
                            // An immediate stop can spin in ChunkMap.processUnloads on unfinished generation.
                            helper.runAfterDelay(100, helper::succeed);
                        } else {
                            addHall(world, origin);
                            waited = 0;
                            helper.runAfterDelay(20, this::advance);
                        }
                        return;
                    }
                }
                helper.assertTrue(waited < 500, "Timed out waiting for stage " + name);
                helper.runAfterDelay(1, this::advance);
            } catch (IOException | RuntimeException failure) {
                close();
                throw new IllegalStateException("Scene capture failed", failure);
            }
        }

        void export(SceneStagingOfferS2C offer) throws IOException {
            String name = offer.mapKey();
            var file = SceneAssetStore.getInstance().getStagingAssetFile(offer.stagingId());
            helper.assertTrue(file != null, "Missing staged " + name);
            byte[] raw = Files.readAllBytes(file.toPath());
            String hash = SceneAssetCodec.calculateSha256(raw);
            helper.assertTrue(hash.equals(offer.descriptor().sha256()), "Staging digest mismatch " + name);
            var model = SceneAssetCodec.decode(raw);
            helper.assertTrue(model.formatVersion == SceneAssetCodec.FORMAT_VERSION_V3
                    && model.sourceBounds.equals(bounds) && model.haloBounds.equals(bounds.inflate(1))
                    && model.sections.size() == offer.descriptor().sectionCount()
                    && model.sections.size() == bounds.totalSections(), "Incomplete section capture " + name);
            // Compare decoded cells with the live world before making further changes.
            int nonAir = 0;
            for (var section : model.sections) {
                for (int i = 0; i < section.blockIndices.length; i++) {
                    BlockPos pos = new BlockPos(((bounds.minSectionX() + section.relX) << 4) + (i & 15),
                            ((bounds.minSectionY() + section.relY) << 4) + (i >> 8),
                            ((bounds.minSectionZ() + section.relZ) << 4) + ((i >> 4) & 15));
                    if (!bounds.contains(pos.getX(), pos.getY(), pos.getZ())) continue;
                    var state = world.getBlockState(pos);
                    if (!state.isAir()) nonAir++;
                    helper.assertTrue(section.palette.get(section.blockIndices[i]).equals(
                            state.isAir() ? "minecraft:air" : SceneCaptureService.serializeBlockState(state)),
                            "Scene block drift at " + pos);
                }
            }
            helper.assertTrue(nonAir > 0, "Empty capture " + name);
            byte[] v2 = SceneAssetCodec.encode(model, SceneAssetCodec.FORMAT_VERSION_V2);
            var decoded = SceneAssetCodec.decode(v2);
            helper.assertTrue(decoded.formatVersion == SceneAssetCodec.FORMAT_VERSION_V2
                    && Arrays.equals(raw, SceneAssetCodec.encode(decoded, SceneAssetCodec.FORMAT_VERSION_V3)),
                    "V2 round-trip did not reproduce the actual staged bytes");
            Files.write(Path.of("staged", name + ".hscene"), raw, StandardOpenOption.CREATE_NEW);
            Files.write(Path.of("samples", name + ".hscene"), v2, StandardOpenOption.CREATE_NEW);
            manifest.append(name).append(',').append(model.sections.size()).append(',').append(nonAir)
                    .append(',').append(raw.length).append(',').append(hash)
                    .append(',').append(v2.length).append(',').append(SceneAssetCodec.calculateSha256(v2)).append('\n');
        }

        void close() {
            var id = player.getUUID();
            SceneCaptureService.getInstance().onPlayerDisconnect(id);
            SceneStagingService.getInstance().onPlayerDisconnect(id);
            SceneSelectionSessionManager.getInstance().onPlayerDisconnect(id);
            MenuGateService.removeByUuid(id);
            world.getServer().getPlayerList().deop(player.getGameProfile());
            player.close();
        }
    }
}
