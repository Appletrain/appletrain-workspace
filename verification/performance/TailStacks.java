import jdk.jfr.consumer.RecordedStackTrace;
import jdk.jfr.consumer.RecordingFile;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.time.Instant;

/** Extract main thread sample timestamps and buckets without exporting full stacks or VM arguments. */
public final class TailStacks {
    private static String classify(RecordedStackTrace stack) {
        if (stack == null) return "unknown";
        boolean safe = false, graphics = false, present = false, role = false, chunk = false;
        for (var frame : stack.getFrames()) {
            var method = frame.getMethod();
            if (method == null) continue;
            String name = method.getType().getName(), key = method.getName();
            if (name.endsWith(".ListRoleInRoundCommand")) return "roster";
            if (name.endsWith(".GameMode") && key.contains("SafeTime")) safe = true;
            if (name.endsWith(".TrainHudChrome") && key.contains("Hotbar")) return "hotbar";
            if (name.endsWith(".RoleStateClientService") || name.endsWith(".RoleStateClientCache")
                    || name.endsWith(".MoonDuelWorldComponent")) return "duel";
            if (name.contains(".TrainingGround")) return "training";
            if (name.contains(".RoleExtensionRegistry") || name.endsWith(".RoleCatalogImpl")) role = true;
            if (name.contains("ChunkHolder") || name.contains("ServerChunkCache")) chunk = true;
            if (name.startsWith("org.lwjgl.opengl.") || name.contains("NativeImage")) graphics = true;
            if (name.startsWith("org.lwjgl.glfw.") && key.contains("SwapBuffers")) present = true;
        }
        if (safe) return "safe";
        if (role) return "roleRegistry";
        if (chunk) return "chunks";
        if (present) return "present";
        if (graphics) return "graphics";
        return "other";
    }

    public static void main(String[] args) throws Exception {
        for (String line : Files.readAllLines(Path.of(args[0]))) {
            String[] row = line.split("\t", 5);
            long threadId = Long.parseLong(row[1]);
            Instant start = Instant.ofEpochMilli(Long.parseLong(row[2]));
            long length = Long.parseLong(row[3]);
            try (var recording = new RecordingFile(Path.of(row[4]))) {
                while (recording.hasMoreEvents()) {
                    var event = recording.readEvent();
                    String name = event.getEventType().getName();
                    boolean nativeCall = name.equals("jdk.NativeMethodSample");
                    if (!nativeCall && !name.equals("jdk.ExecutionSample")) continue;
                    var thread = event.getThread("sampledThread");
                    if (thread == null || thread.getJavaThreadId() != threadId) continue;
                    long time = Duration.between(start, event.getStartTime()).toNanos();
                    if (time < 0 || time >= length) continue;
                    String kind = nativeCall ? "native" : "java";
                    System.out.println(row[0] + "\t" + time + "\t" + kind + "\t" + classify(event.getStackTrace()));
                }
            }
        }
    }
}
