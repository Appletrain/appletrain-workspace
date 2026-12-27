package org.appletrain.perf;

import com.google.gson.Gson;
import com.sun.management.ThreadMXBean;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.UUID;

import static java.util.concurrent.TimeUnit.SECONDS;

/** Single-owner, bounded capture. No per-frame formatting, logging or filesystem access. */
final class Window {
    private static final Logger LOG = LoggerFactory.getLogger("AppletrainPerf");
    private final Start start;
    private final String side;
    private final int clients;
    private final long ready;
    private final long[] gaps, ticks, tails;
    private final java.lang.management.ThreadMXBean cpu;
    private final long[] cpuNs, spanNs;
    private long cpuStart, spanStart;
    private long first, previous, wallStart;
    private int count, minPlayers = Integer.MAX_VALUE, maxPlayers;
    private Counters before;

    Window(Start start, String side, int clients) {
        this.start = start;
        this.side = side;
        this.clients = clients;
        boolean server = side.equals("server");
        int capacity = (start.seconds() + 1) * (server ? 200 : 1000);
        gaps = new long[capacity];
        ticks = new long[server ? capacity : 0];
        tails = new long[ticks.length];
        cpu = Boolean.getBoolean("appletrain.perf.threadCpu") ? ManagementFactory.getThreadMXBean() : null;
        if (cpu != null && (!cpu.isCurrentThreadCpuTimeSupported() || !cpu.isThreadCpuTimeEnabled())) {
            throw new IllegalStateException("Requested thread CPU clock is unavailable");
        }
        cpuNs = cpu == null ? null : new long[capacity];
        spanNs = cpu == null ? null : new long[capacity];
        ready = System.nanoTime() + SECONDS.toNanos(start.warmup());
        LOG.info("Armed {} capture {}", side, start.run());
    }

    private record Counters(long bytes, long gcCount, long gcMs, long heap) {
        static Counters read() {
            long gcCount = 0, gcMs = 0;
            for (var gc : ManagementFactory.getGarbageCollectorMXBeans()) {
                long n = gc.getCollectionCount(), ms = gc.getCollectionTime();
                if (n < 0 || ms < 0) {
                    gcCount = gcMs = -1;
                    break;
                }
                gcCount += n;
                gcMs += ms;
            }
            long bytes = ManagementFactory.getThreadMXBean() instanceof ThreadMXBean bean
                    && bean.isThreadAllocatedMemorySupported() && bean.isThreadAllocatedMemoryEnabled()
                    ? bean.getCurrentThreadAllocatedBytes() : -1;
            return new Counters(bytes, gcCount, gcMs, ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed());
        }
    }

    // Bracket the tick itself. The GameTest pace() wait runs AFTER the end event.
    void startTick() {
        if (cpu != null) {
            spanStart = System.nanoTime();
            cpuStart = cpu.getCurrentThreadCpuTime();
        }
    }

    boolean sample(long tickNs, long tailNs, int players) {
        long now = System.nanoTime();
        if (now - ready < 0) return false;
        if (before == null) {
            before = Counters.read();
            wallStart = System.currentTimeMillis();
            first = previous = System.nanoTime();
            if (cpu != null) {
                spanStart = previous;
                cpuStart = cpu.getCurrentThreadCpuTime();
            }
            return false;
        }
        if (count == gaps.length || now <= previous || (ticks.length > 0 && tickNs <= 0)) {
            LOG.error("Invalid or overflowing capture {}, discarded", start.run());
            return true;
        }
        minPlayers = Math.min(minPlayers, players);
        maxPlayers = Math.max(maxPlayers, players);
        gaps[count] = now - previous;
        if (cpu != null) {
            long current = cpu.getCurrentThreadCpuTime();
            cpuNs[count] = current - cpuStart;
            spanNs[count] = now - spanStart;
            cpuStart = current;
            spanStart = now;
        }
        if (ticks.length > 0) {
            ticks[count] = tickNs;
            tails[count] = tailNs;
        }
        previous = now;
        count++;
        if (now - first < SECONDS.toNanos(start.seconds())) return false;

        var result = new Capture(1, start.run(), side, Thread.currentThread().threadId(), start.warmup(), start.seconds(), wallStart, clients,
                minPlayers, maxPlayers, before, Counters.read(), Arrays.copyOf(gaps, count),
                ticks.length == 0 ? ticks : Arrays.copyOf(ticks, count),
                tails.length == 0 ? tails : Arrays.copyOf(tails, count),
                cpu == null ? null : Arrays.copyOf(cpuNs, count),
                cpu == null ? null : Arrays.copyOf(spanNs, count));
        Thread.startVirtualThread(result::write);
        return true;
    }

    private record Capture(int schema, UUID run, String side, long threadId, int warmup, int seconds, long epochMs,
                           int clients, int minPlayers, int maxPlayers, Counters before, Counters after,
                           long[] gapsNs, long[] ticksNs, long[] tailsNs, long[] cpuNs, long[] spanNs) {
        void write() {
            Path dir = Path.of("appletrain-perf");
            try {
                Files.createDirectories(dir);
                Path out = dir.resolve(run + "-" + side + ".json");
                Path pending = Files.createTempFile(dir, "capture-", ".part");
                try (var writer = Files.newBufferedWriter(pending)) {
                    new Gson().toJson(this, writer);
                }
                Files.move(pending, out);
                LOG.info("Saved {} samples to {}", gapsNs.length, out);
            } catch (IOException | RuntimeException error) {
                LOG.error("Could not save capture {}", run, error);
            }
        }
    }
}
