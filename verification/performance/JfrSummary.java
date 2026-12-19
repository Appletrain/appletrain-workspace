import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedFrame;
import jdk.jfr.consumer.RecordingFile;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.DoubleSummaryStatistics;
import java.util.List;
import java.util.Locale;
import java.util.TreeMap;

/** Read a Java 21 profile recording without exporting player names, paths or full stacks. */
public final class JfrSummary {
    private static final String DATA_SYNC = "dev.upcraft.datasync.DataSyncMod";
    private static final String COORDINATOR = "com.habitrain.lottery.bridge.SkinStateCoordinator";
    private static final String INVENTORY = "net.minecraft.world.entity.player.Inventory";
    private static final String ARRAY_ITR = "com.google.common.collect.Iterators$ArrayItr";
    private static final double MIB = 1024 * 1024;

    private Instant start = Instant.MAX, end = Instant.MIN;
    private long rss = -1, afterGc = -1, direct = -1, allocations, server, inventory;
    private int serverSamples, inventorySamples, parkSamples, allocationSamples;
    private final List<Double> probeWaits = new ArrayList<>();
    private final DoubleSummaryStatistics pauses = new DoubleSummaryStatistics();
    private final TreeMap<Long, long[]> timeline = new TreeMap<>();
    private long jvmStartMs = -1;

    private void memory(RecordedEvent event, int column, long bytes) {
        long[] row = timeline.computeIfAbsent(event.getStartTime().toEpochMilli(), key -> new long[]{-1, -1, -1});
        row[column] = Math.max(row[column], bytes);
    }

    private void writeTimeline(Path output) throws IOException {
        if (jvmStartMs < 0) throw new IllegalArgumentException("Missing JFR JVMInformation");
        try (var out = Files.newBufferedWriter(output)) {
            out.write("uptime_ms,rss_bytes,after_gc_bytes,direct_bytes\n");
            for (var entry : timeline.entrySet()) {
                out.write(Long.toString(entry.getKey() - jvmStartMs));
                for (long bytes : entry.getValue()) {
                    out.write(',');
                    if (bytes >= 0) out.write(Long.toString(bytes));
                }
                out.newLine();
            }
        }
    }

    private static boolean hasFrame(RecordedEvent event, String owner, String name) {
        var stack = event.getStackTrace();
        if (stack == null) return false;
        for (RecordedFrame frame : stack.getFrames()) {
            if (!frame.isJavaFrame()) continue;
            var method = frame.getMethod();
            if (name.equals(method.getName()) && owner.equals(method.getType().getName())) return true;
        }
        return false;
    }

    private void accept(RecordedEvent event) {
        if (event.getStartTime().isBefore(start)) start = event.getStartTime();
        if (event.getEndTime().isAfter(end)) end = event.getEndTime();
        switch (event.getEventType().getName()) {
            case "jdk.JVMInformation" -> jvmStartMs = event.getLong("jvmStartTime");
            case "jdk.ResidentSetSize" -> {
                long bytes = event.getLong("size");
                rss = Math.max(rss, bytes);
                memory(event, 0, bytes);
            }
            case "jdk.DirectBufferStatistics" -> {
                long bytes = event.getLong("memoryUsed");
                direct = Math.max(direct, bytes);
                memory(event, 2, bytes);
            }
            case "jdk.GCHeapSummary" -> {
                if ("After GC".equals(event.getString("when"))) {
                    long bytes = event.getLong("heapUsed");
                    afterGc = Math.max(afterGc, bytes);
                    memory(event, 1, bytes);
                }
            }
            case "jdk.GCPhasePause" -> pauses.accept(event.getDuration().toNanos() / 1e6);
            case "jdk.ThreadPark" -> {
                parkSamples++;
                var thread = event.getThread();
                if (thread != null && ("main".equals(thread.getJavaName()) || "Render thread".equals(thread.getJavaName()))
                        && hasFrame(event, DATA_SYNC, "checkInternetAccess")) {
                    probeWaits.add(event.getDuration().toNanos() / 1e6);
                }
            }
            case "jdk.ObjectAllocationSample" -> {
                allocationSamples++;
                long weight = event.getLong("weight");
                allocations += weight;
                if (event.getThread() == null || !"Server thread".equals(event.getThread().getJavaName())) return;
                serverSamples++;
                server += weight;
                if (ARRAY_ITR.equals(event.getClass("objectClass").getName())
                        && hasFrame(event, COORDINATOR, "fingerprint")
                        && (hasFrame(event, INVENTORY, "getItem") || hasFrame(event, "net.minecraft.class_1661", "method_5438"))) {
                    inventorySamples++;
                    inventory += weight;
                }
            }
        }
    }

    private static String number(double value) {
        return value < 0 || !Double.isFinite(value) ? "null" : String.format(Locale.ROOT, "%.3f", value);
    }

    private void print() {
        if (start.isAfter(end)) throw new IllegalArgumentException("Empty recording");
        double seconds = Duration.between(start, end).toNanos() / 1e9;
        System.out.printf(Locale.ROOT, """
                {"observedSeconds":%s,"parkSamples":%d,"dataSyncMainParkMs":%s,
                 "rssPeakMiB":%s,"afterGcPeakMiB":%s,"directPeakMiB":%s,"vramMiB":null,
                 "pauseCount":%d,"pauseTotalMs":%s,"pauseMaxMs":%s,
                 "allocationSamples":%d,"estimatedMiBPerSecond":%s,
                 "serverThreadSamples":%d,"serverThreadEstimatedMiBPerSecond":%s,
                 "inventoryIteratorSamples":%d,"inventoryIteratorEstimatedMiB":%s}
                """, number(seconds), parkSamples, probeWaits,
                number(rss / MIB), number(afterGc / MIB), number(direct / MIB), pauses.getCount(),
                number(pauses.getSum()), number(pauses.getMax()),
                allocationSamples, allocationSamples == 0 ? "null" : number(allocations / MIB / seconds),
                serverSamples, serverSamples == 0 ? "null" : number(server / MIB / seconds),
                inventorySamples, serverSamples == 0 ? "null" : number(inventory / MIB));
    }

    public static void main(String[] args) throws IOException {
        if (args.length < 1 || args.length > 2) throw new IllegalArgumentException("Expected recording.jfr [memory.csv]");
        var summary = new JfrSummary();
        try (var file = new RecordingFile(Path.of(args[0]))) {
            while (file.hasMoreEvents()) summary.accept(file.readEvent());
        }
        if (args.length == 2) summary.writeTimeline(Path.of(args[1]));
        summary.print();
    }
}
