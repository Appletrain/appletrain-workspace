package test;

import com.sun.management.ThreadMXBean;
import java.lang.management.ManagementFactory;

/** Count a warmed loop on the game thread. Keep all measurement setup outside the loop. */
final class ThreadAllocations {
    private ThreadAllocations() {}

    static long measure(int warmup, int queries, Runnable read) {
        if (!(ManagementFactory.getThreadMXBean() instanceof ThreadMXBean bean) || !bean.isThreadAllocatedMemoryEnabled()) {
            throw new AssertionError("Thread allocation counters required");
        }
        for (int i = 0; i < warmup; i++) read.run();
        long start = bean.getCurrentThreadAllocatedBytes();
        for (int i = 0; i < queries; i++) read.run();
        long bytes = bean.getCurrentThreadAllocatedBytes() - start;
        if (start < 0 || bytes < 0) throw new AssertionError("Invalid allocation counters");
        return bytes;
    }
}
