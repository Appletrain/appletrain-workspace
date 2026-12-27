package org.appletrain.perf;

import com.mojang.brigadier.arguments.IntegerArgumentType;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.fabricmc.fabric.api.event.Event;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.networking.v1.PayloadTypeRegistry;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;

import java.util.UUID;

public final class ServerProbe implements ModInitializer {
    private Window active;
    private long tailStart;

    @Override public void onInitialize() {
        PayloadTypeRegistry.playS2C().register(Start.ID, Start.CODEC);
        CommandRegistrationCallback.EVENT.register((dispatcher, registry, environment) ->
                dispatcher.register(Commands.literal("trainperf").requires(src -> src.hasPermission(2))
                        .then(Commands.argument("warmup", IntegerArgumentType.integer(1, 120))
                        .then(Commands.argument("seconds", IntegerArgumentType.integer(5, 300))
                        .executes(ctx -> {
                            var source = ctx.getSource();
                            if (active != null) {
                                source.sendFailure(Component.literal("Performance capture already running"));
                                return 0;
                            }
                            var start = new Start(UUID.randomUUID(), IntegerArgumentType.getInteger(ctx, "warmup"),
                                    IntegerArgumentType.getInteger(ctx, "seconds"));
                            int clients = begin(source.getServer(), start);
                            source.sendSuccess(() -> Component.literal("Performance capture " + start.run()
                                    + " / clients: " + clients), false);
                            return 1;
                        })))));
        ServerLifecycleEvents.SERVER_STOPPED.register(server -> active = null);
        var end = ServerTickEvents.END_SERVER_TICK;
        var before = ResourceLocation.parse("appletrain_perf:before");
        var after = ResourceLocation.parse("appletrain_perf:after");
        if (Boolean.getBoolean("appletrain.perf.threadCpu")) {
            ServerTickEvents.START_SERVER_TICK.addPhaseOrdering(before, Event.DEFAULT_PHASE);
            ServerTickEvents.START_SERVER_TICK.register(before, server -> {
                if (active != null) active.startTick();
            });
        }
        end.addPhaseOrdering(before, Event.DEFAULT_PHASE);
        end.addPhaseOrdering(Event.DEFAULT_PHASE, after);
        end.register(before, server -> {
            if (active != null) tailStart = System.nanoTime();
        });
        end.register(after, server -> {
            if (active == null) return;
            long[] ring = server.getTickTimesNanos();
            // Fabric 1.21.1 END fires after vanilla writes this tick's ring entry.
            long mspt = ring[Math.floorMod(server.getTickCount(), ring.length)];
            if (active.sample(mspt, System.nanoTime() - tailStart, server.getPlayerList().getPlayerCount())) active = null;
        });
    }

    private int begin(MinecraftServer server, Start start) {
        int sent = 0;
        for (var player : server.getPlayerList().getPlayers()) {
            if (!ServerPlayNetworking.canSend(player, Start.ID)) continue;
            ServerPlayNetworking.send(player, start);
            sent++;
        }
        active = new Window(start, "server", sent);
        return sent;
    }
}
