package io.wifi.starrailexpress.game;

import com.sun.management.ThreadMXBean;
import io.wifi.starrailexpress.SREConfig;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;

import java.io.IOException;
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;

/** Diagnostic only. Shift passive income independently of the 300-tick vigilante branch. */
class IncomeProbe extends SREMurderGameMode {
    private static final StringBuilder DATA =
            new StringBuilder("server,world,period,delta,wall_ns,cpu_ns,allocated\n");
    private final ThreadMXBean threads = ManagementFactory.getPlatformMXBean(ThreadMXBean.class);
    private final int seconds = Integer.getInteger("perf.incomeSeconds", 15);

    IncomeProbe(ResourceLocation id, int duration, int minimum) {
        super(id, duration, minimum);
        if ((seconds != 15 && seconds != 17) || SREConfig.instance().passiveMoneyInterval != 15
                || SREConfig.instance().passiveMoneyAmount != 5 || !threads.isThreadCpuTimeEnabled())
            throw new IllegalStateException("Unexpected initial income or JVM settings");
        // In-memory only, in this disposable JVM. The production configuration and jars are untouched.
        SREConfig.instance().passiveMoneyInterval = seconds;
    }

    private int total(ServerLevel level) {
        int sum = 0;
        for (var player : level.players()) sum += SREPlayerShopComponent.KEY.get(player).balance;
        return sum;
    }

    @Override
    public void tickServerGameLoop(ServerLevel world, SREGameWorldComponent game) {
        long time = world.getGameTime();
        if (time % 20 != 0) {
            super.tickServerGameLoop(world, game);
            return;
        }
        int before = total(world);
        long initial = threads.getCurrentThreadAllocatedBytes();
        long cpu = threads.getCurrentThreadCpuTime();
        long start = System.nanoTime();
        super.tickServerGameLoop(world, game);
        long wall = System.nanoTime() - start;
        long work = threads.getCurrentThreadCpuTime() - cpu;
        long bytes = threads.getCurrentThreadAllocatedBytes() - initial;
        DATA.append(world.getServer().getTickCount()).append(',').append(time).append(',')
                .append(SREConfig.instance().passiveMoneyInterval * 20).append(',').append(total(world) - before)
                .append(',').append(wall).append(',').append(work).append(',').append(bytes).append('\n');
    }

    static void write() throws IOException {
        Files.writeString(Path.of("income.csv"), DATA);
    }
}
