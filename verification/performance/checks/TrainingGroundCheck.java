package test;

import io.qihai.content.item.TrainingGroundEditSelection;
import io.qihai.content.item.TrainingGroundExitCleanup;
import io.qihai.content.item.TrainingGroundIsolation;
import io.qihai.content.item.TrainingGroundZone;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.decoration.ArmorStand;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;

import static io.qihai.content.item.TrainingGroundIsolation.*;

/** Real entities and zone, before the test match. Never loaded by the timed workload. */
public final class TrainingGroundCheck implements ModInitializer {
    private boolean checkedExit;

    @Override public void onInitialize() {
        ServerLifecycleEvents.SERVER_STARTED.register(server -> check(server.overworld()));
        ServerTickEvents.START_SERVER_TICK.register(server -> {
            if (checkedExit || server.getPlayerCount() != 8) return;
            var game = SREGameWorldComponent.KEY.get(server.overworld());
            if (game == null || game.getGameStatus() != SREGameWorldComponent.GameStatus.ACTIVE) return;
            checkedExit = true;
            checkExit(server, game);
        });
    }

    /** Exercise stale tracking in an active game without exposing internals in the release API. */
    @SuppressWarnings("unchecked")
    private static void checkExit(MinecraftServer server, SREGameWorldComponent game) {
        try {
            Class<?> type = TrainingGroundExitCleanup.class;
            var lookup = MethodHandles.privateLookupIn(type, MethodHandles.lookup());
            var inside = (Set<UUID>) lookup.findStaticGetter(type, "INSIDE", Set.class).invokeExact();
            var tick = lookup.findStatic(type, "tick", MethodType.methodType(void.class, MinecraftServer.class));
            var player = server.getPlayerList().getPlayers().getFirst();
            var role = game.getRole(player);
            require(TrainingGroundZone.getServerActive() == null && inside.isEmpty(), "expected idle zone");
            inside.add(player.getUUID());
            inside.add(new UUID(8, 9));
            tick.invokeExact(server);
            require(inside.isEmpty() && role != null && role == game.getRole(player), "stale exit or lost role");
            long bytes = ThreadAllocations.measure(1000, 2000, () -> {
                try {
                    tick.invokeExact(server);
                } catch (Throwable e) {
                    throw new AssertionError(e);
                }
            });
            Files.writeString(Path.of("exit.json"), "{\"cleared\":2,\"idleTicks\":2000,\"allocatedBytes\":" + bytes + "}");
            RosterCheck.verify(server.overworld());
        } catch (Throwable e) {
            throw new AssertionError(e);
        }
    }

    private static void require(boolean passed, String reason) {
        if (!passed) throw new AssertionError(reason);
    }

    private static void check(ServerLevel world) {
        var a = new ArmorStand(world, 0, 1, 0);
        var b = new ArmorStand(world, 1, 1, 1);
        var outside = new ArmorStand(world, 10, 1, 0);
        var zone = new TrainingGroundEditSelection.State(world.dimension(), BlockPos.ZERO, new BlockPos(3, 3, 3));
        require(TrainingGroundZone.activateFromSelection(world, zone), "zone not active");
        try {
            require(TrainingGroundZone.isInsideSimulatedGame(a)
                    && !TrainingGroundZone.isInsideSimulatedGame(outside), "zone membership");
            pushActor(null);
            popActor(null);
            require(currentActor() == null && !shouldFilterTargets(), "idle query");
            pushActor(a);
            require(currentActor() == a && shouldFilterTargets(), "scope not entered");
            require(canCurrentActorAffect(b) && !canCurrentActorAffect(outside), "inside to outside");
            require(CompletableFuture.supplyAsync(TrainingGroundIsolation::currentActor).join() == null,
                    "actor leaked across threads");
            pushActor(outside);
            require(currentActor() == outside && !canCurrentActorAffect(a), "outside to inside");
            popActor(outside);
            require(currentActor() == a, "nested restore");
            pushActor(b);
            popActor(a);
            require(currentActor() == b, "out-of-order removal");
            popActor(null);
            require(currentActor() == null && canCurrentActorAffect(outside), "wildcard pop");
            pushActor(a);
            clearCurrentThread();
            require(currentActor() == null, "lifecycle cleanup");
        } finally {
            clearCurrentThread();
            TrainingGroundZone.clear(world);
        }
        require(!TrainingGroundZone.isInsideSimulatedGame(a) && TrainingGroundZone.canAffect(a, outside),
                "inactive zone blocked interaction");

        long bytes = ThreadAllocations.measure(50_000, 100_000,
                () -> require(currentActor() == null, "empty query"));
        try {
            Files.writeString(Path.of("isolation.json"), "{\"emptyReads\":100000,\"allocatedBytes\":" + bytes + "}");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
