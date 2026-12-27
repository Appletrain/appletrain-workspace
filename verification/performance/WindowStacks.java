import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

/** Restrict JFR samples to a measured window. Emit class/method IDs, never process arguments or full stacks. */
public final class WindowStacks {
    private final Map<String, Long> execution = new HashMap<>(), allocation = new HashMap<>();
    private final Set<String> owners;
    private final Map<String, Long> counts = new HashMap<>();
    private final long thread;

    WindowStacks(long threadId, Path classes) throws IOException {
        thread = threadId;
        owners = Set.copyOf(Files.readAllLines(classes));
    }

    private void accept(RecordedEvent event) {
        String type = event.getEventType().getName();
        boolean cpu = type.equals("jdk.ExecutionSample");
        if (!cpu && !type.equals("jdk.ObjectAllocationSample")) return;
        var target = cpu ? event.getThread("sampledThread") : event.getThread();
        if (target == null || thread != target.getJavaThreadId()) return;
        String first = "(no stack)", project = "(outside workspace)";
        String caller = null;
        var stack = event.getStackTrace();
        if (stack != null) {
            boolean leaf = true;
            for (var frame : stack.getFrames()) {
                if (!frame.isJavaFrame()) continue;
                var method = frame.getMethod();
                String name = method.getType().getName();
                String key = name + "." + method.getName();
                if (leaf) first = key;
                leaf = false;
                int nested = name.indexOf('$');
                if (owners.contains(nested < 0 ? name : name.substring(0, nested))) {
                    if (project.equals("(outside workspace)")) project = key;
                    else if (!project.equals(key)) {
                        caller = key;
                        break;
                    }
                }
            }
        }
        var map = cpu ? execution : allocation;
        long weight = cpu ? 1 : event.getLong("weight");
        map.merge("leaf\t" + first, weight, Long::sum);
        map.merge("workspace\t" + project, weight, Long::sum);
        if (caller != null) {
            String link = "caller\t" + project + " <- " + caller;
            map.merge(link, weight, Long::sum);
            if (!cpu) counts.merge(link, 1L, Long::sum);
        }
        if (!cpu) {
            var allocated = event.getClass("objectClass");
            if (allocated != null) counts.merge("object\t" + project + " -> " + allocated.getName(), 1L, Long::sum);
            counts.merge("leaf\t" + first, 1L, Long::sum);
            counts.merge("workspace\t" + project, 1L, Long::sum);
        }
    }

    private static void print(String kind, Map<String, Long> values) {
        values.entrySet().stream().sorted(Map.Entry.<String, Long>comparingByValue().reversed()
                .thenComparing(Map.Entry::getKey)).forEach(entry ->
                System.out.println(kind + "\t" + entry.getValue() + "\t" + entry.getKey()));
    }

    public static void main(String[] args) throws IOException {
        Instant start = Instant.ofEpochMilli(Long.parseLong(args[1]));
        Instant end = start.plusNanos(Long.parseLong(args[2]));
        var stats = new WindowStacks(Long.parseLong(args[3]), Path.of(args[4]));
        try (var file = new RecordingFile(Path.of(args[0]));
             var pauses = Files.newBufferedWriter(Path.of(args[5]))) {
            pauses.write("startNs\tendNs\n");
            while (file.hasMoreEvents()) {
                var event = file.readEvent();
                if (event.getEventType().getName().equals("jdk.GCPhasePause")
                        && event.getStartTime().isBefore(end) && event.getEndTime().isAfter(start)) {
                    long from = Duration.between(start, event.getStartTime()).toNanos();
                    long to = Duration.between(start, event.getEndTime()).toNanos();
                    pauses.write(from + "\t" + to + "\n");
                }
                if (!event.getStartTime().isBefore(start) && event.getStartTime().isBefore(end)) stats.accept(event);
            }
        }
        System.out.println("metric\tweight\tgroup\tmethod");
        print("executionSamples", stats.execution);
        print("allocationBytes", stats.allocation);
        print("allocationSamples", stats.counts);
    }
}
