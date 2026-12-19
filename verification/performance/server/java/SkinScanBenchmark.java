package io.wifi.starrailexpress.game;

import com.habitrain.lottery.storage.PlayerLotteryStore;
import com.sun.management.ThreadMXBean;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerAFKComponent;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.GameType;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;

/** A fresh flat GameTest world, with local synthetic connections and real END_SERVER_TICK callbacks. */
public final class SkinScanBenchmark implements FabricGameTest {
    private static boolean running;

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 8000)
    public void activeWindow(GameTestHelper helper) {
        if (Boolean.getBoolean("perf.checkSkins")) {
            try {
                new SkinLifecycleProbe(helper).run();
            } catch (ReflectiveOperationException failure) {
                throw new AssertionError("Cannot observe the inventory mirror", failure);
            }
            return;
        }
        int count = Integer.getInteger("perf.players", 20);
        int warmup = Integer.getInteger("perf.warmup", 600);
        int samples = Integer.getInteger("perf.ticks", 6000);
        var world = helper.getLevel();
        var server = world.getServer();
        var game = SREGameWorldComponent.KEY.get(world);
        var actors = new ArrayList<TestPlayer>();
        var threads = ManagementFactory.getPlatformMXBean(ThreadMXBean.class);
        helper.assertTrue(threads != null && threads.isThreadAllocatedMemoryEnabled(), "Allocation counters unavailable");
        helper.assertTrue(PlayerLotteryStore.get().isTakeoverActive(), "Player profiles are not active");
        GameLifecycleEvents.ALLOW_GAME_END.register((level, winner, loose) -> !running);
        running = true;
        var times = new long[samples];
        var serverBytes = new long[samples + 1];
        var allBytes = new long[samples + 1];
        var clocks = new long[samples + 1];
        class Batch {
            void finish() {
                running = false;
                if (game.isRunning()) GameUtils.finalizeGame(world);
                for (var actor : actors) actor.close();
                actors.clear();
            }

            void tick(int tick) {
                try {
                    if (tick == -3) {
                        for (int i = 0; i < count; i++) {
                            var actor = new TestPlayer(world, "Bench" + i);
                            actors.add(actor);
                            actor.setGameMode(GameType.ADVENTURE);
                            game.addRole(actor, i % 4 == 0 ? TMMRoles.KILLER : TMMRoles.CIVILIAN, false);
                        }
                    }
                    if (tick == 0) {
                        for (var actor : actors) actor.setGameMode(GameType.ADVENTURE);
                        var areas = AreasWorldComponent.KEY.get(world);
                        areas.setRoomCount(40);
                        GameUtils.setForcedReadyPlayers(actors.stream().map(TestPlayer::getUUID).toList());
                        var mode = new SREMurderGameMode(SRE.id("perf"), 24000, 1);
                        GameUtils.trueStartGame(world, mode, 24000);
                        GameUtils.initializeGame(world);
                        areas.setPlayArea(actors.getFirst().getBoundingBox().inflate(100, 30, 100));
                        for (int i = 0; i < count; i++) {
                            TestPlayer actor = actors.get(i);
                            game.addRole(actor, i % 4 == 0 ? TMMRoles.KILLER : TMMRoles.CIVILIAN, false);
                            actor.getInventory().setItem(12, new ItemStack(Items.APPLE));
                        }
                    }
                    if (tick >= 0) {
                        helper.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE, "Round ended early");
                        helper.assertTrue(server.getPlayerList().getPlayerCount() == count, "Lost player");
                        for (int i = 0; i < count; i++) {
                            var actor = actors.get(i);
                            helper.assertTrue(!PlayerLotteryStore.get().isLoadFailed(actor.getUUID()), "Failed profile");
                            if (tick % 100 == i) {
                                SREPlayerAFKComponent.KEY.get(actor).updateActivity();
                                actor.getInventory().setItem(12, new ItemStack(Items.APPLE, 1 + tick / 100 % 2));
                            }
                            actor.channel.runPendingTasks();
                            Object packet;
                            while ((packet = actor.channel.readOutbound()) != null) io.netty.util.ReferenceCountUtil.release(packet);
                        }
                    }
                    int n = tick - warmup;
                    if (n >= 0) {
                        long[] ticks = server.getTickTimesNanos();
                        if (n > 0) times[n - 1] = ticks[Math.floorMod(server.getTickCount() - 1, ticks.length)];
                        serverBytes[n] = threads.getCurrentThreadAllocatedBytes();
                        allBytes[n] = threads.getTotalThreadAllocatedBytes();
                        clocks[n] = System.nanoTime();
                    }
                    if (n < samples) {
                        helper.runAfterDelay(1, () -> tick(tick + 1));
                        return;
                    }
                    finish();
                    StringBuilder csv = new StringBuilder("mspt_ns,server_bytes,jvm_bytes,elapsed_ns\n");
                    for (int i = 0; i < n; i++) {
                        helper.assertTrue(times[i] > 0, "Missing timing");
                        csv.append(times[i]).append(',').append(serverBytes[i+1] - serverBytes[i]).append(',')
                                .append(allBytes[i+1] - allBytes[i]).append(',').append(clocks[i+1] - clocks[i]).append('\n');
                    }
                    Files.writeString(Path.of("ticks.csv"), csv);
                    helper.succeed();
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                } catch (RuntimeException | Error e) {
                    finish();
                    throw e;
                }
            }
        }
        new Batch().tick(-3);
    }
}
