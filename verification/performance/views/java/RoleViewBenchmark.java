package io.wifi.starrailexpress.game;

import com.sun.management.ThreadMXBean;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.RoleVisibilityService;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerAFKComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.cca.SRERoleWorldComponent;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.nbt.Tag;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.protocol.common.ClientboundCustomPayloadPacket;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.world.level.GameType;
import org.ladysnake.cca.internal.base.ComponentUpdatePayload;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.UUID;

/** One process, one ACTIVE window, real SRE grants and CCA payloads on local server connections. */
public final class RoleViewBenchmark implements FabricGameTest {
    private static final int PERIOD = 20;
    private final int count = Integer.getInteger("perf.players", 20);
    private final int warmup = Integer.getInteger("perf.warmup", 600);
    private final int samples = Integer.getInteger("perf.ticks", 6000);
    private final String fault = System.getProperty("perf.fault", "none");
    private final List<TestPlayer> actors = new ArrayList<>();
    private final IdentityHashMap<ServerPlayer, Integer> actorSlots = new IdentityHashMap<>();
    private final ThreadMXBean threads = ManagementFactory.getPlatformMXBean(ThreadMXBean.class);
    private final List<java.lang.management.GarbageCollectorMXBean> collectors =
            ManagementFactory.getGarbageCollectorMXBeans();
    private final Sample[] rows = new Sample[samples + 1];
    private long evaluations;
    private ServerPlayer probeViewer;
    private long probeTargets;
    private boolean active;
    private boolean grantedOnWire;
    private TestPlayer observedViewer, observedTarget;
    private final Sample pending = new Sample();
    private final Diagnostics diagnostics = Boolean.getBoolean("perf.diagnostics") ? new Diagnostics() : null;
    private final StringBuilder roster = new StringBuilder("player,uuid,x,y,z,role\n");

    /** Extra observers only for diagnostic runs. Do not retain NBT, ticket values or player identifiers. */
    private final class Diagnostics {
        private final StringBuilder components = new StringBuilder("tick,key,bytes,ticket\n");
        private final StringBuilder saves = new StringBuilder("server,flush,force,wall_ns,cpu_ns\n");
        private final StringBuilder updates = new StringBuilder();
        private boolean measuring;
        private long before, cpu;

        Diagnostics() {
            ServerLifecycleEvents.BEFORE_SAVE.register((server, flush, force) -> {
                if (!measuring) return;
                before = System.nanoTime();
                cpu = threads.getCurrentThreadCpuTime();
            });
            ServerLifecycleEvents.AFTER_SAVE.register((server, flush, force) -> {
                if (!measuring) return;
                long elapsed = System.nanoTime() - before;
                long work = threads.getCurrentThreadCpuTime() - cpu;
                saves.append(server.getTickCount()).append(',').append(flush).append(',').append(force)
                        .append(',').append(elapsed).append(',').append(work).append('\n');
            });
        }

        void packet(TestPlayer recipient, ComponentUpdatePayload<?> update) {
            boolean ticket = false;
            if (update.componentKeyId().equals(SREPlayerShopComponent.KEY.getId())) {
                var tag = new RegistryFriendlyByteBuf(update.buf().duplicate(), recipient.registryAccess()).readNbt();
                ticket = tag != null && tag.hasUUID("OfferTicket");
            }
            updates.append(update.componentKeyId()).append(',').append(update.buf().readableBytes())
                    .append(',').append(ticket ? 1 : 0).append('\n');
        }

        void finishTick(int tick) {
            if (measuring) {
                int start = 0;
                for (int end; (end = updates.indexOf("\n", start)) >= 0; start = end + 1) {
                    components.append(tick).append(',').append(updates, start, end + 1);
                }
            }
            updates.setLength(0);
        }

        void write() throws IOException {
            measuring = false;
            Files.writeString(Path.of("components.csv"), components);
            Files.writeString(Path.of("saves.csv"), saves);
        }
    }

    private static final class Sample {
        long clock, allocated, total, tickNs, provider, packets, componentPackets, componentBytes;
        long rolePackets, roleBytes, grants, checks, hits, denied, shown, withdrawn, leaks;
        int viewerTargets, deniedTargets;

        void append(StringBuilder csv, int index, Sample end) {
            csv.append(index).append(',').append(tickNs).append(',').append(end.allocated - allocated)
                    .append(',').append(end.total - total).append(',').append(end.clock - clock)
                    .append(',').append(end.provider - provider).append(',').append(packets)
                    .append(',').append(componentPackets).append(',').append(componentBytes)
                    .append(',').append(rolePackets).append(',').append(roleBytes).append(',').append(grants)
                    .append(',').append(checks).append(',').append(hits).append(',').append(denied)
                    .append(',').append(shown).append(',').append(withdrawn).append(',').append(leaks)
                    .append(',').append(viewerTargets).append(',').append(deniedTargets).append('\n');
        }
    }

    private void start(ServerLevel world) {
        var areas = AreasWorldComponent.KEY.get(world);
        areas.setRoomCount(40);
        for (var actor : actors) actor.setGameMode(GameType.ADVENTURE);
        GameUtils.setForcedReadyPlayers(actors.stream().map(TestPlayer::getUUID).toList());
        // Keep the actual lifecycle. Avoid the random role draw and its per-role side effects.
        var mode = new SREMurderGameMode(SRE.id("perf_views"), 24000, 1) {
            @Override public void initializeGame(ServerLevel level, SREGameWorldComponent game, List<ServerPlayer> players) {
                game.clearRoleMap(false);
                for (int i = 0; i < actors.size(); i++)
                    game.addRole(actors.get(i), i % 4 == 0 ? TMMRoles.KILLER : TMMRoles.CIVILIAN, false);
            }
        };
        GameUtils.trueStartGame(world, mode, 24000);
        GameUtils.initializeGame(world);
        var game = SREGameWorldComponent.KEY.get(world);
        for (int i = 0; i < actors.size(); i++) {
            var actor = actors.get(i);
            actor.teleportTo(x(i), -60, z(i));
            roster.append(actor.getScoreboardName()).append(',').append(actor.getUUID())
                    .append(',').append(actor.getX()).append(',').append(actor.getY()).append(',').append(actor.getZ())
                    .append(',').append(game.getRole(actor).identifier()).append('\n');
        }
        areas.setPlayArea(actors.getFirst().getBoundingBox().inflate(100, 30, 100));
        // Discard JOIN and lobby traffic before checking the first ACTIVE window.
        for (var actor : actors) {
            actor.channel.runPendingTasks();
            Object packet;
            while ((packet = actor.channel.readOutbound()) != null) ReferenceCountUtil.release(packet);
            actor.channel.pipeline().addLast(new ChannelOutboundHandlerAdapter() {
                @Override public void write(ChannelHandlerContext context, Object packet, ChannelPromise promise)
                        throws Exception {
                    // CCA releases the payload buffer after write. Only inspect a duplicate in this callback.
                    if (active && observedTarget != null) observe(actor, packet);
                    super.write(context, packet, promise);
                }
            });
        }
    }

    // The vanilla initial spawn radius is random even with the same GameTest seed.
    private static double x(int index) { return 1.5 + 2 * (index % 8); }
    private static double z(int index) { return 1.5 + 2 * (index / 8); }

    private void observe(TestPlayer recipient, Object packet) {
        pending.packets++;
        if (!(packet instanceof ClientboundCustomPayloadPacket custom)
                || !(custom.payload() instanceof ComponentUpdatePayload<?> update)) return;
        pending.componentPackets++;
        pending.componentBytes += update.buf().readableBytes();
        if (diagnostics != null) diagnostics.packet(recipient, update);
        if (!update.componentKeyId().equals(SRERoleWorldComponent.KEY.getId())) return;
        pending.rolePackets++;
        pending.roleBytes += update.buf().readableBytes();
        var tag = new RegistryFriendlyByteBuf(update.buf().duplicate(), recipient.registryAccess()).readNbt();
        if (tag == null || tag.getInt("roleViewVersion") != SRERoleWorldComponent.VIEW_VERSION
                || !tag.getBoolean("active") || tag.getBoolean("finalRoles")) {
            pending.leaks++;
            return;
        }
        var roles = tag.getCompound("roles");
        var inspections = tag.getList("inspected", Tag.TAG_INT_ARRAY);
        var id = observedTarget.getUUID();
        boolean marked = !inspections.isEmpty();
        if (tag.contains("inspected") && (recipient != observedViewer || inspections.size() != 1
                || !id.equals(NbtUtils.loadUUID(inspections.getFirst())))) pending.leaks++;
        boolean civilian = actorSlots.get(recipient) % 4 != 0;
        String self = recipient.getUUID().toString();
        if (!(civilian ? TMMRoles.CIVILIAN : TMMRoles.KILLER).identifier().toString().equals(roles.getString(self))
                || (civilian && roles.size() != (marked ? 2 : 1))) pending.leaks++;
        if (recipient != observedTarget && (roles.contains(id.toString()) != marked
                || (marked && !TMMRoles.CIVILIAN.identifier().toString().equals(roles.getString(id.toString())))))
            pending.leaks++;
        if (recipient == observedViewer && marked != grantedOnWire) {
            if (marked) pending.shown++;
            else pending.withdrawn++;
            grantedOnWire = marked;
        }
    }

    private RoleVisibilityService.View probe(RoleVisibilityService service, TestPlayer viewer, Sample row) {
        // Other server callbacks also invoke the provider. Only count distinct peers of this exact snapshot here.
        probeTargets = 0;
        probeViewer = viewer;
        try {
            var view = service.snapshot(viewer);
            row.checks++;
            boolean inspected = view.inspected().contains(observedTarget.getUUID());
            if (!view.active() || view.finalRoles() || view.roles().get(viewer.getUUID()) != TMMRoles.CIVILIAN
                    || view.inspected().size() != (inspected ? 1 : 0) || view.roles().size() != (inspected ? 2 : 1)
                    || (inspected && view.roles().get(observedTarget.getUUID()) != TMMRoles.CIVILIAN))
                row.leaks++;
            return view;
        } finally {
            probeViewer = null;
        }
    }

    private void exercise(ServerLevel world, int tick, Sample row) {
        var game = SREGameWorldComponent.KEY.get(world);
        var service = RoleVisibilityService.get(world);
        var cycle = tick / PERIOD;
        var phase = tick % PERIOD;
        int offset = 4 * (cycle % (count / 4));
        var viewer = actors.get(offset + 1);
        var target = actors.get(offset + 2);
        var other = actors.get(offset + 3);
        observedViewer = viewer;
        observedTarget = target;
        UUID id = target.getUUID();
        int kind = cycle % 4;
        if (phase == 0 && !fault.equals("no-grants")) {
            if (service.grant(viewer, target, kind == 0 ? 4 : 16)) row.grants++;
        }
        if (phase == 4 && !(kind == 2 && fault.equals("skip-invalidation"))) {
            switch (kind) {
                case 0 -> { /* automatic expiry on world time */ }
                case 1 -> service.revoke(viewer, id);
                case 2 -> game.addRole(target, TMMRoles.CIVILIAN, false);
                case 3 -> game.addRole(viewer, TMMRoles.CIVILIAN, false);
            }
        }
        var permitted = probe(service, viewer, row);
        row.viewerTargets = Long.bitCount(probeTargets);
        var forbidden = probe(service, other, row);
        row.deniedTargets = Long.bitCount(probeTargets);
        if (permitted.inspected().contains(id) && permitted.roles().get(id) == TMMRoles.CIVILIAN) row.hits++;
        if (!forbidden.inspected().contains(id) && !forbidden.roles().containsKey(id)) row.denied++;
        for (int i = 0; i < count; i++) {
            var actor = actors.get(i);
            if (game.getRole(actor) != (i % 4 == 0 ? TMMRoles.KILLER : TMMRoles.CIVILIAN)
                    || actor.isSpectator() || !actor.isAlive()) throw new AssertionError("Actor or role changed");
            if (actor.distanceToSqr(x(i), -60, z(i)) > 0.0001)
                throw new AssertionError("Position changed for " + actor.getScoreboardName() + " at tick " + tick);
            if (tick % 100 == i) SREPlayerAFKComponent.KEY.get(actor).updateActivity();
            actor.channel.runPendingTasks();
            Object packet;
            while ((packet = actor.channel.readOutbound()) != null) ReferenceCountUtil.release(packet);
        }
        row.packets = pending.packets;
        row.componentPackets = pending.componentPackets;
        row.componentBytes = pending.componentBytes;
        row.rolePackets = pending.rolePackets;
        row.roleBytes = pending.roleBytes;
        row.shown = pending.shown;
        row.withdrawn = pending.withdrawn;
        row.leaks += pending.leaks;
        if (diagnostics != null) diagnostics.finishTick(tick);
        pending.packets = pending.componentPackets = pending.componentBytes = pending.rolePackets = pending.roleBytes = 0;
        pending.shown = pending.withdrawn = pending.leaks = 0;
    }

    private void gc(StringBuilder csv, String phase) {
        for (var collector : collectors) csv.append(phase).append(',').append(collector.getName()).append(',')
                .append(collector.getCollectionCount()).append(',').append(collector.getCollectionTime()).append('\n');
    }

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 12000)
    public void activeWindow(GameTestHelper helper) {
        var world = helper.getLevel();
        var server = world.getServer();
        var game = SREGameWorldComponent.KEY.get(world);
        helper.assertTrue(count == 20 || count == 40, "Unsupported roster size");
        helper.assertTrue(threads != null && threads.isThreadAllocatedMemoryEnabled(), "No allocation counters");
        GameLifecycleEvents.ALLOW_GAME_END.register((level, winner, loose) -> !active);
        RoleVisibilityService.registerInstinctProvider(Integer.MAX_VALUE, (level, viewer, own, target, role) -> {
            if (level == world) {
                evaluations++;
                if (viewer == probeViewer && viewer != target) {
                    var index = actorSlots.get(target);
                    if (index != null) probeTargets |= 1L << index;
                }
            }
            return RoleVisibilityService.InstinctOverride.pass();
        });
        for (int i = 0; i <= samples; i++) rows[i] = new Sample();
        var gcCsv = new StringBuilder("phase,collector,count,ms\n");
        active = true;
        class Window {
            int previousTick;
            long firstWorldTick;
            int firstServerTick;

            void finish() {
                active = false;
                if (game.isRunning()) GameUtils.finalizeGame(world);
                for (var actor : actors) actor.close();
                actors.clear();
                actorSlots.clear();
            }

            void tick(int tick) {
                try {
                    if (tick == -3) {
                        // Keep the four-tick instinct scan out of phase with invalidations at n % 20 == 4.
                        // No players exist yet. The warmup and the measured window keep their full length.
                        if (Math.floorMod(world.getGameTime() + 3 + warmup, PERIOD) != 1) {
                            helper.runAfterDelay(1, () -> tick(-3));
                            return;
                        }
                        for (int i = 0; i < count; i++) {
                            String name = "ViewBench" + i;
                            var uuid = UUID.nameUUIDFromBytes(name.getBytes(StandardCharsets.US_ASCII));
                            var cookie = CommonListenerCookie.createInitial(new com.mojang.authlib.GameProfile(uuid, name), false);
                            var actor = new TestPlayer(world, cookie);
                            actors.add(actor);
                            actorSlots.put(actor, i);
                        }
                    }
                    if (tick > 0) helper.assertTrue(server.getTickCount() == previousTick + 1, "Non-contiguous ticks");
                    previousTick = server.getTickCount();
                    if (tick == 0) start(world);
                    if (tick >= 0) {
                        helper.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE, "Round ended");
                        helper.assertTrue(server.getPlayerList().getPlayerCount() == count, "Lost player");
                    }
                    int n = tick - warmup;
                    if (n == 0) {
                        firstWorldTick = world.getGameTime();
                        firstServerTick = server.getTickCount();
                        if (diagnostics != null) diagnostics.measuring = true;
                        helper.assertTrue(Math.floorMod(firstWorldTick, PERIOD) == 1, "Wrong scan phase");
                        gc(gcCsv, "start");
                    }
                    if (n >= 0) {
                        var times = server.getTickTimesNanos();
                        if (n > 0) rows[n - 1].tickNs = times[Math.floorMod(server.getTickCount() - 1, times.length)];
                        var row = rows[n];
                        row.allocated = threads.getCurrentThreadAllocatedBytes();
                        row.total = threads.getTotalThreadAllocatedBytes();
                        row.clock = System.nanoTime();
                        row.provider = evaluations;
                    }
                    if (n < samples) {
                        if (tick >= 0) exercise(world, n < 0 ? tick : n, n < 0 ? new Sample() : rows[n]);
                        helper.runAfterDelay(1, () -> tick(tick + 1));
                        return;
                    }
                    gc(gcCsv, "end");
                    if (diagnostics != null) diagnostics.write();
                    helper.assertTrue(world.getGameTime() == firstWorldTick + samples, "World clock changed");
                    Files.writeString(Path.of("clocks.csv"), "world,server\n" + firstWorldTick + "," + firstServerTick
                            + "\n" + world.getGameTime() + "," + server.getTickCount() + "\n");
                    finish();
                    var csv = new StringBuilder("tick,mspt_ns,server_bytes,jvm_bytes,elapsed_ns,provider_calls,packets,"
                            + "cca_packets,cca_bytes,view_packets,view_bytes,grants,checks,hits,denied,shown,withdrawn,leaks,"
                            + "viewer_targets,denied_targets\n");
                    for (int i = 0; i < samples; i++) rows[i].append(csv, i, rows[i + 1]);
                    Files.writeString(Path.of("ticks.csv"), csv);
                    Files.writeString(Path.of("gc.csv"), gcCsv);
                    Files.writeString(Path.of("roster.csv"), roster);
                    Files.writeString(Path.of("world.txt"), world.dimension().location() + " " + world.getSeed());
                    Files.write(Path.of("loaded.txt"), FabricLoader.getInstance().getAllMods().stream()
                            .map(mod -> mod.getMetadata().getId()).sorted().toList());
                    helper.succeed();
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                } catch (RuntimeException | Error failure) {
                    if (active) finish();
                    throw failure;
                }
            }
        }
        new Window().tick(-3);
    }
}
