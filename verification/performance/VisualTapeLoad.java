import com.habitrain.core.network.replay.VisualFrames;
import com.habitrain.core.network.replay.VisualTape;
import com.sun.management.ThreadMXBean;
import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.ref.Reference;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;

/**
 * JDK 21 microbenchmark for the production visual tape. From the workspace root:
 * <pre>
 * src=mods/habitrain-core/src/main/java/com/habitrain/core/network/replay
 * out=build/perf-lab/visual
 * javac -d "$out" "$src"/VisualTape.java "$src"/VisualFrames.java verification/performance/VisualTapeLoad.java
 * java -Xms512m -Xmx512m -XX:+UseSerialGC -XX:MarkSweepDeadRatio=0 -XX:ActiveProcessorCount=1 -cp "$out" VisualTapeLoad > "$out"/visual.csv
 * </pre>
 * 40 synthetic changing cameras, 20 simulated minutes accelerated, one warmup and
 * three measured rounds per rate. No game, network, world, HUD, voice or disk.
 * Precomputed inputs are included in the baseline. Time/allocation columns cover
 * only the current phase on the calling thread. Heap columns are JVM-wide deltas
 * from the initial post-GC baseline, sampled at phase end and after forced GC.
 * The first sample includes garbage and can miss transient peaks. MarkSweepDeadRatio=0
 * avoids Serial GC leaving gaps counted as used space between live objects.
 */
public final class VisualTapeLoad {
    private static final ThreadMXBean THREAD = (ThreadMXBean) ManagementFactory.getThreadMXBean();
    private static final MemoryMXBean HEAP = ManagementFactory.getMemoryMXBean();
    private static final int PLAYERS = 40;
    private static final int TICKS = 20 * 60 * 20;
    private static final UUID[] IDS = new UUID[PLAYERS];
    private static final byte[][] CAMERAS = new byte[TICKS][];
    private static long baseline;

    private record Start(long cpu, long allocated) {
        Start() {
            this(THREAD.getCurrentThreadCpuTime(), THREAD.getCurrentThreadAllocatedBytes());
        }
    }

    private static long used() {
        return HEAP.getHeapMemoryUsage().getUsed();
    }

    private static long live() {
        System.gc();
        return used();
    }

    private static void measure(int round, int hz, String phase, int tick, Start start,
                                VisualTape.Metrics m, long packed, Object keep) {
        long cpu = THREAD.getCurrentThreadCpuTime() - start.cpu();
        long allocated = THREAD.getCurrentThreadAllocatedBytes() - start.allocated();
        long end = used() - baseline;
        long retained = live() - baseline;
        Reference.reachabilityFence(keep);
        System.out.printf(Locale.ROOT, "%d,%d,%d,%s,%d,%d,%b,%d,%d,%.3f,%d,%d,%d%n",
                round, PLAYERS, hz, phase, tick, m.countForKind(VisualTape.CAMERA), m.roundFull(),
                m.totalBytes(), packed, cpu / 1e6, allocated, end, retained);
    }

    private static int append(VisualTape.Builder tape, int from, int to, int step) {
        for (int tick = from; tick < to; tick += step) {
            for (int p = 0; p < PLAYERS; p++) {
                byte[] camera = CAMERAS[(tick + p * 101) % TICKS];
                if (!VisualFrames.validCamera(camera)) throw new AssertionError("Invalid camera");
                tape.append(IDS[p], tick, VisualTape.CAMERA, camera);
                if (tape.isRoundFull()) {
                    for (UUID id : IDS) tape.closeLimited(id, tick);
                    return tick + 1;
                }
            }
        }
        return to;
    }

    private static void run(int round, int hz) throws IOException {
        int step = 20 / hz;
        VisualTape.Builder tape = new VisualTape.Builder();
        Start start = new Start();
        int tick = append(tape, 0, TICKS / 2, step);
        measure(round, hz, "append_first", tick, start, tape.metrics(), 0, tape);

        start = new Start();
        if (!tape.isRoundFull()) tick = append(tape, tick, TICKS, step);
        VisualTape.Metrics m = tape.metrics();
        measure(round, hz, "append_second", tick, start, m, 0, tape);
        if (m.totalBytes() > VisualTape.MAX_ROUND || m.streamCount() != PLAYERS
                || (m.roundFull() ? m.closedStreamCount() != PLAYERS
                                 : m.countForKind(VisualTape.CAMERA) != PLAYERS * TICKS / step)) {
            throw new AssertionError("Unexpected tape size or missing streams");
        }

        start = new Start();
        Map<UUID, byte[]> packed = tape.compress();
        long bytes = 0;
        for (byte[] stream : packed.values()) bytes += stream.length;
        measure(round, hz, "compress", tick, start, m, bytes, tape);
        tape = null;
        measure(round, hz, "packed_only", tick, new Start(), m, bytes, packed);

        // ReplayVisualDownload keeps up to three decoded streams. Decode all
        // subjects in sequence and verify every event against the input.
        var cache = new ArrayList<List<VisualTape.Event>>();
        start = new Start();
        int frames = 0;
        for (int p = 0; p < PLAYERS; p++) {
            var events = VisualTape.decode(packed.get(IDS[p]));
            cache.add(events);
            if (cache.size() > 3) cache.removeFirst();
            int expectedTick = 0;
            for (var event : events) {
                if (event.kind() == VisualTape.END_VIEW && event == events.getLast()) continue;
                if (event.tick() != expectedTick || event.kind() != VisualTape.CAMERA
                        || !java.util.Arrays.equals(event.data(), CAMERAS[(expectedTick + p * 101) % TICKS])) {
                    throw new AssertionError("Round-trip mismatch");
                }
                frames++;
                expectedTick += step;
            }
        }
        if (frames != m.countForKind(VisualTape.CAMERA)) throw new AssertionError("Frame count changed");
        measure(round, hz, "decode_verify", tick, start, m, bytes, cache);
        Reference.reachabilityFence(packed);
    }

    public static void main(String[] args) throws IOException {
        if (!THREAD.isThreadCpuTimeEnabled() || !THREAD.isThreadAllocatedMemoryEnabled()) {
            throw new IllegalStateException("Enable HotSpot thread CPU and allocation counters");
        }
        for (int p = 0; p < PLAYERS; p++) IDS[p] = new UUID(1, p);
        for (int i = 0; i < TICKS; i++) {
            double angle = i * 0.013;
            CAMERAS[i] = VisualTape.bytes(out -> VisualFrames.writeCamera(out, 16 * Math.sin(angle),
                    66, 16 * Math.cos(angle), (float) (Math.toDegrees(angle) % 360), 0, 70,
                    false, false, 0, true, 1, 1, 1, 1, 0, 0, false));
        }
        System.out.println("round,players,hz,phase,elapsed_ticks,camera_events,round_full,tape_bytes,"
                + "packed_bytes,thread_cpu_ms,allocated_bytes,end_heap_delta_bytes,live_heap_delta_bytes");
        VisualTape.Metrics empty = new VisualTape.Builder().metrics();
        for (int hz : new int[]{20, 10}) {
            baseline = live();
            run(0, hz);
        }
        baseline = live();
        for (int round = 1; round <= 3; round++) {
            for (int hz : new int[]{20, 10}) {
                run(round, hz);
                measure(round, hz, "released", 0, new Start(), empty, 0, null);
            }
        }
    }
}
