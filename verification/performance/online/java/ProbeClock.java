package io.wifi.starrailexpress.game;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.locks.LockSupport;

/** Optional GameTest-only 20 Hz deadline clock. Sleep occurs outside Minecraft's engine timer. */
public final class ProbeClock {
    private static long start;
    private static int origin;
    private static long[] arrivals;
    private static final long PERIOD = 50_000_000L;
    private ProbeClock() {}
    private static int first;
    private static com.sun.management.ThreadMXBean counter;
    private static long[][] lifecycle;
    private static long last, cpu, bytes;

    static void beginAdmission(int tick, com.sun.management.ThreadMXBean thread) {
        first = tick;
        counter = thread;
        lifecycle = new long[100][3];
        last = System.nanoTime();
        cpu = counter.getCurrentThreadCpuTime();
        bytes = counter.getCurrentThreadAllocatedBytes();
    }

    static void endAdmission(int round, net.minecraft.server.MinecraftServer server, StringBuilder dest) {
        long[] times = server.getTickTimesNanos();
        int length = server.getTickCount() - first;
        if (length <= 0 || length >= times.length) throw new AssertionError("Admission window outside engine ring");
        for (int i = 0; i < length; i++) {
            int tick = first + i;
            if (lifecycle[i][0] <= 0) throw new AssertionError("Missing post-task time for " + tick);
            dest.append(round).append(',').append(tick).append(',').append(times[Math.floorMod(tick, times.length)]);
            for (long value : lifecycle[i]) dest.append(',').append(value);
            dest.append('\n');
        }
        lifecycle = null;
        counter = null;
    }

    static void sample(int serverTick, int n, int count) throws Exception {
        if (n == 0) {
            origin = serverTick;
            arrivals = new long[count + 1];
            start = System.nanoTime();
        }
        arrivals[n] = System.nanoTime() - start;
        if (n != count) return;
        start = 0;
    }

    static void dump(int round) throws Exception {
        var csv = new StringBuilder("tick,server,elapsed_ns,interval_ns,late_ns\n");
        for (int i = 0; i < arrivals.length; i++) {
            csv.append(i).append(',').append(origin + i).append(',').append(arrivals[i]).append(',')
                    .append(i == 0 ? 0 : arrivals[i] - arrivals[i-1]).append(',')
                    .append(Math.max(0, arrivals[i] - i * PERIOD)).append('\n');
        }
        Files.writeString(Path.of("clock-" + round + ".csv"), csv);
        arrivals = null;
    }

    public static void waitAfterTick(int tick) {
        if (lifecycle != null && tick >= first) {
            int index = tick - first;
            if (index >= lifecycle.length) throw new AssertionError("Admission stalled");
            long now = System.nanoTime(), work = counter.getCurrentThreadCpuTime(), size = counter.getCurrentThreadAllocatedBytes();
            lifecycle[index][0] += now - last;
            lifecycle[index][1] += work - cpu;
            lifecycle[index][2] += size - bytes;
            last = now;
            cpu = work;
            bytes = size;
        }
        if (start == 0 || tick < origin) return;
        long deadline = start + (tick - origin + 1L) * PERIOD;
        long remaining;
        while ((remaining = deadline - System.nanoTime()) > 0 && !Thread.currentThread().isInterrupted())
            LockSupport.parkNanos(remaining);
    }
}
