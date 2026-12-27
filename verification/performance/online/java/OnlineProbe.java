package io.wifi.starrailexpress.game;

import com.mojang.authlib.GameProfile;
import com.sun.management.OperatingSystemMXBean;
import com.sun.management.ThreadMXBean;
import io.netty.util.ReferenceCountUtil;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.RoleVisibilityService;
import io.wifi.starrailexpress.api.SREGameModes;
import io.wifi.starrailexpress.api.SRERole;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.api.replay.GameReplayManager;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerAFKComponent;
import io.wifi.starrailexpress.cca.SRERoleDataPlayerComponent;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import io.wifi.starrailexpress.network.NetworkStatistics;
import jdk.jfr.Configuration;
import jdk.jfr.Recording;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.fabricmc.fabric.impl.networking.RegistrationPayload;
import net.fabricmc.fabric.impl.networking.server.ServerNetworkingImpl;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.network.DisconnectionDetails;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.game.ClientboundLevelParticlesPacket;
import net.minecraft.network.protocol.common.ClientboundCustomPayloadPacket;
import org.agmas.noellesroles.packet.HurricaneS2CPacket;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.world.level.GameType;
import net.minecraft.world.phys.AABB;
import org.agmas.noellesroles.content.entity.HurricaneEntity;
import org.agmas.noellesroles.content.item.JetpackItem;
import org.agmas.noellesroles.init.ModEntities;

import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.ref.WeakReference;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;

/** Real server ticks in an accelerated GameTest. Never load on a regular server. */
public final class OnlineProbe implements FabricGameTest {
    private final int players = Integer.getInteger("perf.players", 40);
    private final int warm = Integer.getInteger("perf.warmup", 1200);
    private final int ticks = Integer.getInteger("perf.ticks", 6000);
    private final boolean verifyFixes = Boolean.getBoolean("perf.verifyFixes");
    private final long[] stormFrames = new long[players], stormDust = new long[players];
    private final int modern = Integer.getInteger("perf.modern", verifyFixes ? 40 : 0);
    private final int rounds = Integer.getInteger("perf.rounds", 1);
    private final boolean admission = Boolean.getBoolean("perf.admission");
    private final boolean transport = Boolean.getBoolean("perf.networkLeave");
    private final boolean integrity = Boolean.getBoolean("perf.integrity");
    private final boolean paced = Boolean.getBoolean("perf.paced");
    private final StringBuilder burst = new StringBuilder("round,phase,server_tick,players,wall_ns,cpu_ns,allocated_bytes,engine_ns\n");
    private final java.util.Map<Integer,long[]> batches = new java.util.LinkedHashMap<>();
    private int joinTick, leaveTick;
    private final StringBuilder admissionWindow = new StringBuilder(
            "round,server_tick,engine_ns,wall_to_end_ns,main_cpu_ns,allocated_bytes\n");
    private final boolean murder = Boolean.getBoolean("perf.murder");
    private final boolean storm = Boolean.getBoolean("perf.storm");
    private final boolean moving = Boolean.getBoolean("perf.moving");
    private final List<TestPlayer> actors = new ArrayList<>();
    private final List<WeakReference<TestPlayer>> retired = new ArrayList<>();
    private final ThreadMXBean thread = ManagementFactory.getPlatformMXBean(ThreadMXBean.class);
    private final OperatingSystemMXBean os = ManagementFactory.getPlatformMXBean(OperatingSystemMXBean.class);
    private final BufferPoolMXBean direct = ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)
            .stream().filter(b -> b.getName().equals("direct")).findFirst().orElseThrow();
    private final List<java.lang.management.GarbageCollectorMXBean> collectors = ManagementFactory.getGarbageCollectorMXBeans();
    private final StringBuilder memory = new StringBuilder("round,phase,online,used_bytes,direct_bytes,retired,reachable,names,jetpack,network\n");
    private final StringBuilder stages = new StringBuilder("round,stage,wall_ns,cpu_ns,allocated_bytes\n");
    private final StringBuilder windows = new StringBuilder("round,wall_ns,process_cpu_ns,gcs,gc_ms,visual_bytes,particle_bytes,visual_full,player_streams,first_full_tick\n");
    private final StringBuilder roles = new StringBuilder("round,role\n");
    private final long[][] rows = new long[ticks][8];
    private int round, previous;
    private long startWall, startCpu, gcCount, gcTime, mainCpu, allocated, total;
    private long packets, particles;
    private ServerLevel level;
    private GameTestHelper helper;
    private HurricaneEntity hurricane;
    private Recording recording;
    private Object activeTape;
    private java.lang.reflect.Method isFull;
    private int firstFull;
    private int firstTick = -1;
    private final StringBuilder saves = new StringBuilder("round,server,tick,wall_ns,cpu_ns\n");
    private long saveWall, saveCpu;

    private void observeSaves() {
        ServerLifecycleEvents.BEFORE_SAVE.register((server, flush, force) -> {
            if (firstTick < 0) return;
            saveCpu = thread.getCurrentThreadCpuTime();
            saveWall = System.nanoTime();
        });
        ServerLifecycleEvents.AFTER_SAVE.register((server, flush, force) -> {
            if (firstTick < 0) return;
            long elapsed = System.nanoTime() - saveWall;
            long cpu = thread.getCurrentThreadCpuTime() - saveCpu;
            saves.append(round).append(',').append(server.getTickCount()).append(',')
                    .append(server.getTickCount() - firstTick).append(',').append(elapsed).append(',')
                    .append(cpu).append('\n');
        });
    }

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 120000)
    public void session(GameTestHelper helper) throws Exception {
        this.helper = helper;
        level = helper.getLevel();
        helper.assertTrue(thread.isCurrentThreadCpuTimeSupported() && thread.isThreadAllocatedMemoryEnabled(), "No counters");
        GameLifecycleEvents.ALLOW_GAME_END.register((world, winner, loose) -> world != level);
        Files.write(Path.of("loaded.txt"), FabricLoader.getInstance().getAllMods().stream()
                .map(m -> m.getMetadata().getId()).sorted().toList());
        if (Boolean.getBoolean("perf.saves")) observeSaves();
        if (storm && verifyFixes && modern > 0) checkHurricaneCodec();
        if (Boolean.getBoolean("perf.configTest")) AdmissionProbe.verify(level);
        checkpoint("initial");
        later(5, this::join);
    }

    private void checkHurricaneCodec() {
        var frame = new org.agmas.noellesroles.packet.HurricaneBurst(8, -60, 17, 8, 101, 2026);
        var clipped = frame.clipped((x, y, z) -> y >= -56);
        for (var sample : List.of(frame, clipped)) {
            var buf = new net.minecraft.network.RegistryFriendlyByteBuf(
                    io.netty.buffer.Unpooled.buffer(), level.registryAccess());
            try {
                var codec = ClientboundCustomPayloadPacket.GAMEPLAY_STREAM_CODEC;
                codec.encode(buf, new ClientboundCustomPayloadPacket(new HurricaneS2CPacket(sample)));
                var decoded = codec.decode(buf).payload();
                helper.assertTrue(decoded instanceof HurricaneS2CPacket event && !buf.isReadable()
                        && event.burst().size() == sample.size(), "Hurricane codec mismatch");
            } finally { buf.release(); }
        }
    }

    private interface Action { void run() throws Exception; }

    private void later(int delay, Action action) {
        helper.runAfterDelay(delay, () -> {
            try { action.run(); } catch (Exception e) { throw new RuntimeException(e); }
        });
    }

    private void timed(String name, Action action) throws Exception {
        long bytes = thread.getCurrentThreadAllocatedBytes(), cpu = thread.getCurrentThreadCpuTime(), time = System.nanoTime();
        action.run();
        long elapsed = System.nanoTime() - time, work = thread.getCurrentThreadCpuTime() - cpu;
        long allocated = thread.getCurrentThreadAllocatedBytes() - bytes;
        stages.append(round).append(',').append(name).append(',').append(elapsed).append(',').append(work)
                .append(',').append(allocated).append('\n');
    }

    private void join() throws Exception {
        round++;
        joinTick = level.getServer().getTickCount();
        if (transport) ProbeClock.beginAdmission(joinTick, thread);
        if (!admission) {
            timed("join", () -> {
                for (int i = 0; i < players; i++) createPlayer(i);
            });
            later(10, this::start);
            return;
        }
        batches.clear();
        for (int i = 0; i < players; i++) {
            int index = i;
            io.wifi.starrailexpress.util.LoginAdmission.submit(level.getServer(), () -> true, () -> {
                if (actors.size() != index) throw new AssertionError("Admission order");
                int tick = level.getServer().getTickCount();
                var row = batches.computeIfAbsent(tick, key -> new long[4]);
                long cpu = thread.getCurrentThreadCpuTime(), bytes = thread.getCurrentThreadAllocatedBytes();
                long time = System.nanoTime();
                createPlayer(index);
                row[1] += System.nanoTime() - time;
                row[2] += thread.getCurrentThreadCpuTime() - cpu;
                row[3] += thread.getCurrentThreadAllocatedBytes() - bytes;
                if (++row[0] > 2) throw new AssertionError("Admission budget exceeded");
                if (actors.size() == players) later(10, this::start);
            });
        }
    }

    private void createPlayer(int i) {
        String name = "Load" + (Boolean.getBoolean("perf.rotate") ? round : 1) + "_" + i;
        UUID id = UUID.nameUUIDFromBytes(name.getBytes(StandardCharsets.US_ASCII));
        var actor = new TestPlayer(level, CommonListenerCookie.createInitial(new GameProfile(id, name), false));
        actors.add(actor);
        if (storm && i < modern) {
            var stormChannel = ResourceLocation.fromNamespaceAndPath("noellesroles", "hurricane_v1");
            ServerNetworkingImpl.getAddon(actor.connection).handle(
                    new RegistrationPayload(RegistrationPayload.REGISTER, List.of(stormChannel)));
        }
        if (murder) {
            var channel = ResourceLocation.fromNamespaceAndPath("habitrain_core", "visual_session");
            ServerNetworkingImpl.getAddon(actor.connection).handle(
                    new RegistrationPayload(RegistrationPayload.REGISTER, List.of(channel)));
        }
    }

    private long engineTime(int tick) {
        var times = level.getServer().getTickTimesNanos();
        int age = level.getServer().getTickCount() - tick;
        if (age < 1 || age >= times.length) throw new AssertionError("Tick no longer in ring");
        return times[Math.floorMod(tick, times.length)];
    }

    private void recordJoins() {
        if (!admission) {
            burst.append(round).append(",join,").append(joinTick).append(',').append(players)
                    .append(",,,,").append(engineTime(joinTick)).append('\n');
            return;
        }
        long time = 0, cpu = 0, bytes = 0;
        for (var entry : batches.entrySet()) {
            var row = entry.getValue();
            time += row[1]; cpu += row[2]; bytes += row[3];
            burst.append(round).append(",join,").append(entry.getKey()).append(',');
            for (long field : row) burst.append(field).append(',');
            burst.append(engineTime(entry.getKey())).append('\n');
        }
        stages.append(round).append(",join,").append(time).append(',').append(cpu).append(',').append(bytes).append('\n');
    }

    private void start() throws Exception {
        if (transport) {
            ProbeClock.endAdmission(round, level.getServer(), admissionWindow);
            Files.writeString(Path.of("join-window.csv"), admissionWindow);
        }
        if (transport || admission) recordJoins();
        var areas = AreasWorldComponent.KEY.get(level);
        areas.setRoomCount(40);
        areas.setPlayArea(new AABB(-12, -64, -12, 36, -40, 28));
        for (var actor : actors) actor.setGameMode(GameType.ADVENTURE);
        GameUtils.setForcedReadyPlayers(actors.stream().map(ServerPlayer::getUUID).toList());
        // A/B/B/A isolates one idle role. The rest of the roster and view-grant targets stay fixed.
        var lastRole = Boolean.getBoolean("perf.otaku") && (round == 2 || round == 3)
                ? (SRERole) Class.forName("com.cheese.rolepack.role.OtakuRole").getMethod("role").invoke(null)
                : TMMRoles.CIVILIAN;
        var mode = murder ? SREGameModes.MURDER : new SREMurderGameMode(SRE.id("perf_online"), 24000, 1) {
            @Override public void initializeGame(ServerLevel world, SREGameWorldComponent game, List<ServerPlayer> list) {
                game.clearRoleMap(false);
                for (int i = 0; i < actors.size(); i++) {
                    var role = i % 4 == 0 ? TMMRoles.KILLER : TMMRoles.CIVILIAN;
                    game.addRole(actors.get(i), i == actors.size() - 1 ? lastRole : role, false);
                }
            }
        };
        timed("start", () -> {
            GameUtils.trueStartGame(level, mode, 24000);
            GameUtils.initializeGame(level);
        });
        var game = SREGameWorldComponent.KEY.get(level);
        if (Boolean.getBoolean("perf.otaku")) {
            // The fixed mode bypasses the normal role dispatcher. Initialize its CCA explicitly.
            var last = SRERoleDataPlayerComponent.KEY.get(actors.getLast());
            last.init();
            boolean hasData = last.roleData != null && last.roleData.getClass().getSimpleName().equals("OtakuRoleData");
            helper.assertTrue(hasData == (round == 2 || round == 3), "Wrong Otaku role data");
            if (verifyFixes && hasData) {
                for (var viewer : actors) helper.assertTrue(last.roleData.shouldSyncWith(viewer)
                        == (viewer == actors.getLast()), "Private HUD sent to wrong player");
            }
        }
        for (int i = 0; i < players; i++) {
            var actor = actors.get(i);
            actor.teleportTo(x(i), -60, z(i));
            roles.append(round).append(',').append(game.getRole(actor).identifier()).append('\n');
        }
        drain();
        later(1, () -> tick(-warm));
    }

    private static double x(int i) { return 1.5 + 2 * (i % 8); }
    private static double z(int i) { return 1.5 + 2 * (i / 8); }

    private void drain() {
        packets = particles = 0;
        int index = 0;
        for (var actor : actors) {
            int bursts = 0, vanilla = 0, dust = 0;
            actor.channel.runPendingTasks();
            Object packet;
            while ((packet = actor.channel.readOutbound()) != null) {
                packets++;
                if (packet instanceof ClientboundLevelParticlesPacket) {
                    particles++;
                    vanilla++;
                }
                if (verifyFixes && storm && packet instanceof ClientboundCustomPayloadPacket custom
                        && custom.payload() instanceof HurricaneS2CPacket event) {
                    particles++;
                    bursts++;
                    dust += event.burst().size();
                }
                ReferenceCountUtil.release(packet);
            }
            if (storm && verifyFixes && firstTick >= 0 && hurricane != null) {
                // An EmbeddedChannel flush may straddle a tick. Audit total deliveries per connection.
                if ((index < modern ? vanilla : bursts) != 0) {
                    throw new IllegalStateException("Unexpected hurricane protocol on connection " + index
                            + " legacy=" + vanilla + " compact=" + bursts);
                }
                stormFrames[index] += vanilla + bursts;
                stormDust[index] += vanilla + dust;
            }
            index++;
        }
    }

    private void exercise(int n) {
        int cycle = Math.floorMod(n, 100);
        for (int i = 0; i < players; i++) {
            var actor = actors.get(i);
            if (cycle == i) SREPlayerAFKComponent.KEY.get(actor).updateActivity();
            if (moving && actor.isAlive() && !actor.isSpectator()) {
                // Whole group moves at 0.16 blocks/tick. No teleport packets in the measurement.
                actor.setPos(x(i) + (Math.abs(cycle - 50) - 25) * .16, -60, z(i));
                actor.setYRot((n * 3 + i) % 360);
            }
        }
        if (!murder && n % 20 == 0) {
            int offset = 4 * Math.floorMod(n / 20, players / 4);
            RoleVisibilityService.get(level).grant(actors.get(offset + 1), actors.get(offset + 2), 8);
        }
    }

    private void tick(int n) throws Exception {
        var server = level.getServer();
        var game = SREGameWorldComponent.KEY.get(level);
        helper.assertTrue(server.getPlayerList().getPlayerCount() == players, "Lost player");
        helper.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE, "Round ended");
        if (n > 0) helper.assertTrue(previous + 1 == server.getTickCount(), "Tick gap");
        previous = server.getTickCount();
        if (paced && n >= 0) ProbeClock.sample(previous, n, ticks);
        if (integrity) StorageProbe.onTick(level, actors, previous);
        drain();
        if (n == -1) {
            firstFull = -1;
            if (murder) {
                activeTape = tape();
                isFull = activeTape.getClass().getMethod("isRoundFull");
            }
            checkpoint("active");
            if (storm) {
                hurricane = new HurricaneEntity(ModEntities.HURRICANE, level);
                hurricane.setPos(8, -60, 17);
                hurricane.setMaxAgeSeconds(6000);
                helper.assertTrue(level.addFreshEntity(hurricane), "Hurricane not added");
            }
            if (Boolean.getBoolean("perf.jfr")) {
                recording = new Recording(Configuration.getConfiguration("profile"));
                recording.enable("jdk.ExecutionSample").withPeriod(Duration.ofMillis(2));
                recording.enable("jdk.ResidentSetSize").withPeriod(Duration.ofMillis(200));
                recording.enable("jdk.DirectBufferStatistics").withPeriod(Duration.ofMillis(200));
                recording.start();
            }
        }
        if (n == 0) {
            firstTick = previous;
            gcCount = collectors.stream().mapToLong(c -> c.getCollectionCount()).sum();
            gcTime = collectors.stream().mapToLong(c -> c.getCollectionTime()).sum();
            startCpu = os.getProcessCpuTime();
            startWall = System.nanoTime();
        }
        if (n >= 0) {
            if (murder && firstFull < 0 && (boolean) isFull.invoke(activeTape)) firstFull = n;
            long cpu = thread.getCurrentThreadCpuTime(), bytes = thread.getCurrentThreadAllocatedBytes();
            long jvm = thread.getTotalThreadAllocatedBytes();
            if (n > 0) {
                var times = server.getTickTimesNanos();
                var row = rows[n - 1];
                row[0] = times[Math.floorMod(previous - 1, times.length)];
                row[1] = cpu - mainCpu;
                row[2] = bytes - allocated;
                row[3] = jvm - total;
                row[4] = packets;
                row[5] = particles;
                row[6] = Runtime.getRuntime().totalMemory() - Runtime.getRuntime().freeMemory();
                row[7] = game.roleView().size();
            }
            mainCpu = cpu;
            allocated = bytes;
            total = jvm;
        }
        if (n < ticks) {
            exercise(n);
            later(1, () -> tick(n + 1));
        } else finishWindow();
    }

    private void finishWindow() throws Exception {
        long wall = System.nanoTime() - startWall, process = os.getProcessCpuTime() - startCpu;
        long collections = collectors.stream().mapToLong(c -> c.getCollectionCount()).sum() - gcCount;
        long pause = collectors.stream().mapToLong(c -> c.getCollectionTime()).sum() - gcTime;
        if (paced) ProbeClock.dump(round);
        if (recording != null) {
            recording.stop();
            recording.dump(Path.of("active-" + round + ".jfr"));
            recording.close();
            recording = null;
        }
        windows.append(round).append(',').append(wall).append(',').append(process).append(',')
                .append(collections).append(',').append(pause).append(',').append(visual()).append(',').append(firstFull).append('\n');
        firstTick = -1;
        if (hurricane != null) {
            if (verifyFixes) {
                var audit = new StringBuilder("recipient,compact,deliveries,dust\n");
                for (int i = 0; i < players; i++) {
                    audit.append(i).append(',').append(i < modern).append(',').append(stormFrames[i])
                            .append(',').append(stormDust[i]).append('\n');
                }
                Files.writeString(Path.of("dust.csv"), audit);
                for (int i = 0; i < players; i++) {
                    if (stormFrames[i] != (i < modern ? ticks : 120L * ticks) || stormDust[i] != 120L * ticks)
                        throw new IllegalStateException("Hurricane delivery mismatch at " + i + ": " + stormFrames[i]
                                + " packets and " + stormDust[i] + " dust");
                }
            }
            if (verifyFixes && murder) {
                var recorded = visual().split(",");
                helper.assertTrue(firstFull < 0 && Long.parseLong(recorded[1]) > 0, "Hurricane not recorded or truncated");
            }
            hurricane.discard();
        }
        activeTape = null;
        checkpoint("end");
        if (verifyFixes && Boolean.getBoolean("perf.saves")) {
            var server = level.getServer();
            var data = server.getWorldPath(net.minecraft.world.level.storage.LevelResource.PLAYER_DATA_DIR);
            for (var actor : actors) {
                String id = actor.getStringUUID();
                for (String suffix : List.of(".dat", ".dat_old")) {
                    var tag = net.minecraft.nbt.NbtIo.readCompressed(data.resolve(id + suffix),
                            net.minecraft.nbt.NbtAccounter.unlimitedHeap());
                    helper.assertTrue(tag.getUUID("UUID").equals(actor.getUUID()) && tag.contains("Inventory"),
                            "Player save missing or corrupt");
                }
                for (String category : List.of("advancements", "stats")) {
                    var json = Files.readString(data.resolveSibling(category).resolve(id + ".json"));
                    helper.assertTrue(com.google.gson.JsonParser.parseString(json).isJsonObject(), "Missing save data");
                }
            }
        }
        try (var writer = Files.newBufferedWriter(Path.of("ticks-" + round + ".csv"))) {
            writer.write("tick,mspt_ns,cpu_ns,server_bytes,jvm_bytes,packets,particles,heap_bytes,roles\n");
            int tick = 0;
            for (var row : rows) {
                writer.write(Integer.toString(tick++));
                for (long value : row) writer.write("," + value);
                writer.newLine();
            }
        }
        later(2, this::settle);
    }

    // Use release field names at checkpoints only. Never include a mod's player records in reports.
    private static Object field(Class<?> type, Object target, String name) throws Exception {
        var f = type.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(target);
    }

    private Object tape() throws Exception {
        var owner = Class.forName("com.habitrain.core.game.sre.replay.MatchReplayRecorder");
        var current = field(owner, null, "current");
        helper.assertTrue(current != null, "Missing murder recorder");
        var visual = field(current.getClass(), current, "visual");
        return field(visual.getClass(), visual, "tape");
    }

    private String visual() throws Exception {
        if (!murder) return "0,0,false,0";
        var tape = tape();
        helper.assertTrue(tape == activeTape, "Recorder changed");
        var stats = tape.getClass().getMethod("metrics").invoke(tape);
        var type = stats.getClass();
        // A full tape closes contributors, so count the recorded player streams instead.
        return type.getMethod("totalBytes").invoke(stats) + "," + type.getMethod("particleBytes").invoke(stats)
                + "," + type.getMethod("roundFull").invoke(stats) + ","
                + ((Map<?, ?>) field(tape.getClass(), tape, "streams")).keySet().stream()
                .filter(id -> !new UUID(0, 0).equals(id)).count();
    }

    private void checkpoint(String phase) throws Exception {
        // Deliberate collection outside the timed window. Test weak reachability, not just RSS.
        System.gc();
        long heap = Runtime.getRuntime().totalMemory() - Runtime.getRuntime().freeMemory();
        var jetpack = field(JetpackItem.class, null, "wasWearingJetpack");
        int jetpackSize = jetpack instanceof Map<?, ?> map ? map.size() : ((java.util.Set<?>) jetpack).size();
        memory.append(round).append(',').append(phase).append(',').append(level.getServer().getPlayerList().getPlayerCount())
                .append(',').append(heap).append(',').append(direct.getMemoryUsed()).append(',').append(retired.size())
                .append(',').append(retired.stream().filter(r -> r.get() != null).count()).append(',')
                .append(GameReplayManager.playerNames.size()).append(',').append(jetpackSize).append(',')
                .append(NetworkStatistics.getInstance().getAllPlayerPacketStats().size()).append('\n');
        Files.writeString(Path.of("memory.csv"), memory);
    }

    private void settle() throws Exception {
        if (Boolean.getBoolean("perf.spikes")) {
            for (int i = 0; i < 3; i++) {
                timed("saveTwice", () -> {
                    var roster = level.getServer().getPlayerList();
                    roster.saveAll();
                    roster.saveAll();
                });
            }
            if (verifyFixes) SpikeProbe.verifyFixes(level, actors);
            drain();
            SpikeProbe.knife(level, actors);
        }
        timed("settle", () -> GameUtils.finalizeGame(level));
        helper.assertTrue(!SREGameWorldComponent.KEY.get(level).isRunning(), "Round still active");
        later(20, this::leave);
    }

    private void leave() throws Exception {
        leaveTick = level.getServer().getTickCount();
        if (transport) {
            for (var player : actors) player.addTag("burst_round_" + round);
            timed("leave", () -> {
                var network = level.getServer().getConnection();
                if (!network.getConnections().isEmpty()) throw new AssertionError("Not an isolated server");
                for (var actor : actors) {
                    retired.add(new WeakReference<>(actor));
                    var connection = actor.channel.pipeline().get(net.minecraft.network.Connection.class);
                    if (connection.getPacketListener() != actor.connection) throw new AssertionError("Wrong handler");
                    network.getConnections().add(connection);
                    actor.channel.close().syncUninterruptibly();
                }
                network.tick();
                if (!network.getConnections().isEmpty()) throw new AssertionError("Stale connections");
                for (var actor : actors) actor.channel.finishAndReleaseAll();
            });
            helper.assertTrue(level.getServer().getPlayerCount() == 0, "Network pass left players");
            // Engine timing and disk verification must not overlap.
            later(2, () -> {
                burst.append(round).append(",leave,").append(leaveTick).append(',').append(players)
                        .append(",,,,").append(engineTime(leaveTick)).append('\n');
                StorageProbe.checkDepartures(level, actors, round, Boolean.getBoolean("perf.rotate"));
                actors.clear();
                Files.writeString(Path.of("bursts.csv"), burst);
                later(298, this::after);
            });
            return;
        }
        timed("leave", () -> {
            for (var actor : actors) {
                retired.add(new WeakReference<>(actor));
                actor.connection.onDisconnect(new DisconnectionDetails(Component.literal("probe")));
                actor.close();
            }
            actors.clear();
        });
        helper.assertTrue(level.getServer().getPlayerList().getPlayerCount() == 0, "Incomplete disconnect");
        later(300, this::after);
    }

    private void after() throws Exception {
        checkpoint("empty");
        if (murder) {
            // GameTest runs faster than wall time. Give async archive writes time before the last GC.
            Thread.sleep(4000);
            checkpoint("delayed");
        }
        Files.writeString(Path.of("stages.csv"), stages);
        Files.writeString(Path.of("windows.csv"), windows);
        Files.writeString(Path.of("roles.csv"), roles);
        if (Boolean.getBoolean("perf.saves")) Files.writeString(Path.of("saves.csv"), saves);
        if (round < rounds) later(1, this::join);
        else {
            if (Boolean.getBoolean("perf.spikes")) SpikeProbe.replay(thread, level);
            helper.succeed();
        }
    }
}
