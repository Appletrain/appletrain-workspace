package io.wifi.starrailexpress.game;

import com.sun.management.ThreadMXBean;
import io.wifi.starrailexpress.api.replay.*;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.game.ClientboundSoundPacket;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.entity.projectile.Projectile;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.phys.EntityHitResult;

import java.lang.management.ManagementFactory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.*;

/** Out-of-window diagnostic calls, independent of the tick statistics. */
final class SpikeProbe {
    static void verifyFixes(ServerLevel level, List<TestPlayer> players) throws Exception {
        if (players.size() != 40) throw new AssertionError("Expected the 40-player fixture");
        checkActorStack(players.get(0), players.get(1));
        // Resolve outside the measurement so the same fixture also loads on the original release.
        var save = Class.forName("io.wifi.starrailexpress.contract.player.PlayerSaves")
                .getMethod("save", ServerPlayer.class);
        var bean = ManagementFactory.getPlatformMXBean(ThreadMXBean.class);
        var root = level.getServer().getWorldPath(LevelResource.PLAYER_DATA_DIR);
        var paths = players.stream().map(p -> root.resolve(p.getUUID() + ".dat")).toList();
        var csv = new StringBuilder("trial,wall_ns,cpu_ns,allocated_bytes,saved,untouched\n");
        for (int trial = 1; trial <= 3; trial++) {
            // A different receipt on every trial detects identical rewrites even on coarse timestamps.
            String marker = "pair_probe_" + UUID.randomUUID();
            var before = new ArrayList<BasicFileAttributes>();
            try {
                for (int i = 0; i < players.size(); i++) {
                    before.add(Files.readAttributes(paths.get(i), BasicFileAttributes.class));
                    if (!players.get(i).addTag(marker)) throw new AssertionError("Missing probe tag");
                }
                long bytes = bean.getCurrentThreadAllocatedBytes(), cpu = bean.getCurrentThreadCpuTime();
                long start = System.nanoTime();
                save.invoke(null, players.get(0));
                save.invoke(null, players.get(1));
                long wall = System.nanoTime() - start;
                cpu = bean.getCurrentThreadCpuTime() - cpu;
                bytes = bean.getCurrentThreadAllocatedBytes() - bytes;

                int saved = 0, untouched = 0;
                for (int i = 0; i < paths.size(); i++) {
                    var path = paths.get(i);
                    var tags = NbtIo.readCompressed(path, NbtAccounter.unlimitedHeap()).getList("Tags", Tag.TAG_STRING);
                    boolean written = false;
                    for (int j = 0; j < tags.size(); j++) written |= marker.equals(tags.getString(j));
                    if (i < 2) {
                        if (!written) throw new AssertionError("Missing player save receipt " + i);
                        saved++;
                    } else {
                        var old = before.get(i);
                        var now = Files.readAttributes(path, BasicFileAttributes.class);
                        if (written || !Objects.equals(old.fileKey(), now.fileKey())
                                || old.size() != now.size() || !old.lastModifiedTime().equals(now.lastModifiedTime())) {
                            throw new AssertionError("Unrelated player saved " + i);
                        }
                        untouched++;
                    }
                }
                csv.append(trial).append(',').append(wall).append(',').append(cpu).append(',').append(bytes)
                        .append(',').append(saved).append(',').append(untouched).append('\n');
            } finally {
                for (var player : players) player.getTags().remove(marker);
            }
        }
        Files.writeString(Path.of("pair-saves.csv"), csv);
    }

    private static void checkActorStack(TestPlayer outer, TestPlayer inner) throws Exception {
        var isolation = Class.forName("io.qihai.content.item.TrainingGroundIsolation");
        var push = isolation.getMethod("pushActor", Entity.class);
        var pop = isolation.getMethod("popActor", Entity.class);
        var current = isolation.getMethod("currentActor");
        try {
            if (current.invoke(null) != null) throw new AssertionError("Stale training actor");
            push.invoke(null, outer);
            if (current.invoke(null) != outer) throw new AssertionError("Missing outer actor");
            push.invoke(null, inner);
            if (current.invoke(null) != inner) throw new AssertionError("Missing inner actor");
            pop.invoke(null, inner);
            if (current.invoke(null) != outer) throw new AssertionError("Outer actor not restored");
            pop.invoke(null, outer);
            if (current.invoke(null) != null) throw new AssertionError("Actor retained");
            push.invoke(null, outer);
            push.invoke(null, inner);
            pop.invoke(null, outer);
            if (current.invoke(null) != inner) throw new AssertionError("Out-of-order pop lost current actor");
        } finally {
            isolation.getMethod("clearCurrentThread").invoke(null);
        }
        if (current.invoke(null) != null) throw new AssertionError("Actor survived training cleanup");
    }

    static void knife(ServerLevel level, List<TestPlayer> players) throws Exception {
        var type = Class.forName("org.agmas.timegap.init.ModEntities").getField("VENDELA_KNIFE").get(null);
        var knife = Class.forName("org.agmas.timegap.content.entity.VendelaKnifeEntity");
        var entity = knife.getConstructor(EntityType.class, Level.class).newInstance(type, level);
        // Minecraft method names are remapped in production.
        var hit = Arrays.stream(knife.getDeclaredMethods())
                .filter(m -> Arrays.equals(m.getParameterTypes(), new Class<?>[]{EntityHitResult.class}))
                .findFirst().orElseThrow();
        hit.setAccessible(true);
        boolean verify = Boolean.getBoolean("perf.verifyFixes");
        var victim = players.get(players.size() / 2);
        if (verify) verifyRecordedImpact(level, hit, entity, victim, "Unowned");
        else hit.invoke(entity, new EntityHitResult(victim));
        var csv = new StringBuilder("recipient,chain_sounds\n");
        int n = 0;
        for (var player : players) {
            long count = chainSounds(player);
            csv.append(++n).append(',').append(count).append('\n');
            if (verify && count != 1) {
                throw new AssertionError("Unowned knife: recipient " + n + " received " + count + " sounds");
            }
        }
        Files.writeString(Path.of("knife.csv"), csv);
        if (verify) {
            var owned = (Projectile) knife.getConstructor(EntityType.class, Level.class).newInstance(type, level);
            // Adjacent killer and civilian in the fixed roster. A direct sound within two blocks
            // can otherwise become a second ACTOR_ONLY cue alongside the WORLD_3D impact.
            var shooter = players.get(12);
            var target = players.get(13);
            if (shooter.distanceToSqr(target) > 4.0) throw new AssertionError("Knife shooter not adjacent");
            owned.setOwner(shooter);
            // Separate this delivery from the first one, including pending channel writes.
            for (var player : players) {
                Object packet;
                while ((packet = player.channel.readOutbound()) != null) io.netty.util.ReferenceCountUtil.release(packet);
            }
            var hitAt = target.position();
            var distances = players.stream().mapToDouble(p -> p.distanceToSqr(hitAt)).toArray();
            verifyRecordedImpact(level, hit, owned, target, "Owned");
            var ownedCsv = new StringBuilder("recipient,chain_sounds,distance_squared\n");
            boolean allReceived = true;
            for (int i = 0; i < players.size(); i++) {
                long extra = chainSounds(players.get(i));
                ownedCsv.append(i + 1).append(',').append(extra).append(',').append(distances[i]).append('\n');
                if (extra != 1) allReceived = false;
            }
            Files.writeString(Path.of("knife-owned.csv"), ownedCsv);
            if (!allReceived) throw new AssertionError("Owned knife delivery mismatch: " + ownedCsv);
            verifyPrivateImpact(level, players, knife);
        }
    }

    private static void verifyPrivateImpact(ServerLevel level, List<TestPlayer> players, Class<?> knife)
            throws Exception {
        var game = io.wifi.starrailexpress.cca.SREGameWorldComponent.KEY.get(level);
        var source = players.get(2);
        var listener = players.get(3);
        var firstRole = game.getRole(source);
        var secondRole = game.getRole(listener);
        try {
            game.addRole(source, org.agmas.noellesroles.role.ModRoles.GHOST, false);
            game.addRole(listener, org.agmas.noellesroles.role.ModRoles.GHOST, false);
            if (!io.wifi.starrailexpress.api.registry.RoleInteractionHooks.privateAudio(source)
                    || !io.wifi.starrailexpress.api.registry.RoleInteractionHooks.privateAudio(listener))
                throw new AssertionError("Missing ghost audio rule");
            var impact = knife.getDeclaredMethod("playImpactSound", ServerLevel.class,
                    net.minecraft.world.phys.Vec3.class, ServerPlayer.class);
            impact.setAccessible(true);
            for (var player : players) {
                Object packet;
                while ((packet = player.channel.readOutbound()) != null) io.netty.util.ReferenceCountUtil.release(packet);
            }
            impact.invoke(null, level, listener.position(), source);
            var csv = new StringBuilder("recipient,chain_sounds\n");
            int index = 0;
            for (var player : players) {
                long count = chainSounds(player);
                csv.append(++index).append(',').append(count).append('\n');
                if (count != (player == source || player == listener ? 1 : 0))
                    throw new AssertionError("Private knife sound mismatch at " + index + ": " + count);
            }
            Files.writeString(Path.of("knife-private.csv"), csv);
        } finally {
            game.addRole(source, firstRole, false);
            game.addRole(listener, secondRole, false);
        }
    }

    private static void verifyRecordedImpact(ServerLevel level, java.lang.reflect.Method hit, Object knife,
                                             ServerPlayer victim, String scenario) throws Exception {
        // Independent sessions keep same-tick cue deduplication from hiding a missed impact.
        var recorder = Class.forName("com.habitrain.core.game.sre.replay.GlobalMatchSoundRecorder");
        var boundsType = Class.forName("com.habitrain.core.api.scene.model.SceneBounds");
        var bounds = boundsType.getConstructor(int.class, int.class, int.class, int.class, int.class, int.class)
                .newInstance(-12, -64, -12, 36, -40, 28);
        if ((boolean) recorder.getMethod("isRecording").invoke(null))
            throw new AssertionError("Knife probe would replace an active sound recording");
        var round = UUID.randomUUID();
        try {
            recorder.getMethod("begin", UUID.class, ServerLevel.class, boundsType, long.class)
                    .invoke(null, round, level, bounds, level.getGameTime());
            hit.invoke(knife, new EntityHitResult(victim));
            var data = recorder.getMethod("finish", UUID.class).invoke(null, round);
            var cues = (List<?>) data.getClass().getMethod("cues").invoke(data);
            var soundId = data.getClass().getMethod("soundId",
                    Class.forName("com.habitrain.core.api.match.replay.ReplayGameSoundData$Cue"));
            String expected = SoundEvents.CHAIN_HIT.getLocation().toString();
            int count = 0;
            for (var cue : cues) if (expected.equals(soundId.invoke(data, cue))) count++;
            if (count != 1) throw new AssertionError(scenario + " knife: " + count + " CHAIN_HIT replay cues");
        } finally {
            recorder.getMethod("reset").invoke(null);
        }
    }

    private static long chainSounds(TestPlayer player) {
        player.channel.runPendingTasks();
        player.channel.flushOutbound();
        return player.channel.outboundMessages().stream().filter(p -> p instanceof ClientboundSoundPacket s
                && s.getSound().value() == SoundEvents.CHAIN_HIT).count();
    }

    static void replay(ThreadMXBean bean, ServerLevel level) throws Exception {
        var event = new ReplayTimelineEvent(new UUID(0, 1), ReplayEventTypes.EventType.CUSTOM_EVENT,
                0, 0, null, null, Component.empty(), false, Map.of());
        var csv = new StringBuilder("events,cpu_ns,allocated_bytes\n");
        for (int size : new int[]{1000, 1000, 2000, 4000, 8000, 8000, 4000, 2000, 1000}) {
            var session = new ReplaySession(level.getServer(), new GameReplayData());
            var recorder = new ReplayRecorder(session);
            long bytes = bean.getCurrentThreadAllocatedBytes(), cpu = bean.getCurrentThreadCpuTime();
            for (int i = 0; i < size; i++) recorder.record(event);
            long elapsed = bean.getCurrentThreadCpuTime() - cpu;
            long allocated = bean.getCurrentThreadAllocatedBytes() - bytes;
            if (session.timelineSnapshot().size() != size) throw new AssertionError("Incomplete replay");
            csv.append(size).append(',').append(elapsed).append(',').append(allocated).append('\n');
        }
        Files.writeString(Path.of("events.csv"), csv);
    }
}
