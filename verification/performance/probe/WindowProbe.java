package io.wifi.starrailexpress.game;

import com.sun.management.OperatingSystemMXBean;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;

/** Diagnostic only. The Fabric tick bracket and the engine clock have different boundaries. */
final class WindowProbe {
    private final java.lang.management.ThreadMXBean threads = ManagementFactory.getThreadMXBean();
    private final java.lang.management.CompilationMXBean compiler = ManagementFactory.getCompilationMXBean();
    private final OperatingSystemMXBean system = ManagementFactory.getPlatformMXBean(OperatingSystemMXBean.class);
    private final java.lang.management.RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
    private final long[] wall, cpu, time, jit, process, uptime;
    private final StringBuilder saves = new StringBuilder("server,wall_ns,cpu_ns\n");
    private long beginWall, beginCpu, saveWall, saveCpu;
    private int index = -1;

    WindowProbe(int samples) {
        if (!threads.isThreadCpuTimeEnabled() || !compiler.isCompilationTimeMonitoringSupported())
            throw new IllegalStateException("Missing CPU or compiler counters");
        wall = new long[samples];
        cpu = new long[samples];
        time = new long[samples + 1];
        jit = new long[samples + 1];
        process = new long[samples + 1];
        uptime = new long[samples + 1];
        ServerTickEvents.START_SERVER_TICK.register(server -> {
            beginWall = System.nanoTime();
            beginCpu = threads.getCurrentThreadCpuTime();
        });
        ServerTickEvents.END_SERVER_TICK.register(server -> {
            if (index >= 0) {
                cpu[index] = threads.getCurrentThreadCpuTime() - beginCpu;
                wall[index] = System.nanoTime() - beginWall;
                index = -1;
            }
        });
        ServerLifecycleEvents.BEFORE_SAVE.register((server, flush, force) -> {
            saveWall = System.nanoTime();
            saveCpu = threads.getCurrentThreadCpuTime();
        });
        ServerLifecycleEvents.AFTER_SAVE.register((server, flush, force) -> {
            long end = System.nanoTime();
            long work = threads.getCurrentThreadCpuTime() - saveCpu;
            saves.append(server.getTickCount()).append(',').append(end - saveWall).append(',')
                    .append(work).append('\n');
        });
    }

    void mark(int n) {
        if (n % 100 == 0) {
            time[n] = System.nanoTime();
            uptime[n] = runtime.getUptime();
            jit[n] = compiler.getTotalCompilationTime();
            process[n] = system.getProcessCpuTime();
        }
        if (n < wall.length) index = n;
    }

    void write() throws IOException {
        var spans = new StringBuilder("tick,wall_ns,cpu_ns\n");
        var counters = new StringBuilder("tick,time_ns,uptime_ms,jit_ms,process_ns\n");
        for (int n = 0; n < time.length; n++) {
            if (n % 100 == 0) counters.append(n).append(',').append(time[n]).append(',').append(uptime[n])
                    .append(',').append(jit[n]).append(',').append(process[n]).append('\n');
            if (n < wall.length) {
                if (wall[n] <= 0 || cpu[n] <= 0) throw new IllegalStateException("Missing probe tick " + n);
                spans.append(n).append(',').append(wall[n]).append(',').append(cpu[n]).append('\n');
            }
        }
        Files.writeString(Path.of("spans.csv"), spans);
        Files.writeString(Path.of("counters.csv"), counters);
        Files.writeString(Path.of("save-events.csv"), saves);
    }
}
