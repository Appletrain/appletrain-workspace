import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordedThread;
import jdk.jfr.consumer.RecordingFile;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.zip.ZipFile;

/** Aggregate an active GameTest recording. No paths, names of players or complete stacks in output. */
public final class ActiveSamples {
    private final Map<String, String> classes = new HashMap<>();
    private final Map<String, String> methods = new HashMap<>();
    private final Set<String> workspace = new HashSet<>();
    private final Map<String, Long> counts = new TreeMap<>();

    private void mappings(Path tiny) throws IOException {
        try (var reader = Files.newBufferedReader(tiny)) {
            if (!"tiny\t2\t0\tofficial\tintermediary\tnamed".equals(reader.readLine()))
                throw new IllegalArgumentException("Expected Loom 1.21.1 mappings");
            String owner = "";
            for (String line; (line = reader.readLine()) != null;) {
                if (line.startsWith("c\t")) {
                    var c = line.split("\t");
                    owner = c[2].replace('/', '.');
                    classes.put(owner, c[3].replace('/', '.'));
                } else if (line.startsWith("\tm\t")) {
                    var m = line.split("\t");
                    methods.put(owner + "." + m[4], m[5]);
                }
            }
        }
    }

    private void record(String metric, String scope, String key, long count) {
        counts.merge(metric + "," + scope + "," + key, count, Long::sum);
    }

    private void event(RecordedEvent event) {
        String metric;
        long count;
        RecordedThread thread;
        switch (event.getEventType().getName()) {
            case "jdk.ExecutionSample" -> {
                metric = "samples";
                thread = event.getThread("sampledThread");
                count = 1;
            }
            case "jdk.ObjectAllocationSample" -> {
                metric = "allocation_weight";
                thread = event.getThread();
                count = event.getLong("weight");
            }
            default -> { return; }
        }
        if (thread == null || !"Server thread".equals(thread.getJavaName())) return;
        record(metric, "total", "all", count);
        if (event.getStackTrace() == null) return;
        Set<String> seen = new HashSet<>();
        boolean first = true, firstMod = true;
        for (var frame : event.getStackTrace().getFrames()) {
            if (!frame.isJavaFrame()) continue;
            var method = frame.getMethod();
            String owner = method.getType().getName();
            String name = methods.getOrDefault(owner + "." + method.getName(), method.getName());
            String key = classes.getOrDefault(owner, owner) + "." + name;
            if (first) {
                record(metric, "leaf", key, count);
                first = false;
            }
            if (seen.add(key)) record(metric, "inclusive", key, count);
            if (firstMod && workspace.contains(owner)) {
                record(metric, "nearest_mod", key, count);
                firstMod = false;
            }
        }
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 4) throw new IllegalArgumentException("Expected active.jfr dist mappings.tiny output.csv");
        var result = new ActiveSamples();
        try (var jars = Files.newDirectoryStream(Path.of(args[1]), "*.jar")) {
            for (var path : jars) {
                try (var jar = new ZipFile(path.toFile())) {
                    jar.stream().map(e -> e.getName()).filter(n -> n.endsWith(".class"))
                            .forEach(n -> result.workspace.add(n.substring(0, n.length() - 6).replace('/', '.')));
                }
            }
        }
        result.mappings(Path.of(args[2]));
        try (var jfr = new RecordingFile(Path.of(args[0]))) {
            while (jfr.hasMoreEvents()) result.event(jfr.readEvent());
        }
        if (!result.counts.containsKey("samples,total,all")) throw new IllegalArgumentException("No server samples");
        try (var output = new PrintWriter(Files.newBufferedWriter(Path.of(args[3])))) {
            output.println("metric,scope,method,value");
            result.counts.forEach((key, count) -> output.println(key + "," + count));
            if (output.checkError()) throw new IOException("Cannot write output");
        }
    }
}
