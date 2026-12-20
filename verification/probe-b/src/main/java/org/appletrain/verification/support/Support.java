package org.appletrain.verification.support;

import com.habitrain.core.api.match.MatchAssignment;
import com.habitrain.core.api.match.MatchEvents;
import com.habitrain.core.api.match.MatchStateApi;
import com.habitrain.core.api.role.v3.C2SValidationGuards;
import com.habitrain.core.api.role.v3.RoleBindings;
import com.habitrain.core.api.role.v3.RoleCatalogApi;
import com.habitrain.core.api.role.v3.RoleChangeApi;
import com.habitrain.core.api.role.v3.RoleKey;
import com.habitrain.core.api.role.v3.RoleView;
import com.habitrain.core.api.role.v3.SkillTargetGuardApi;
import com.habitrain.core.api.role.v3.action.ActionTargetCodec;
import com.habitrain.core.api.role.v3.action.RoleActionContext;
import com.habitrain.core.api.role.v3.action.RoleActionResult;
import com.habitrain.core.api.role.v3.action.RoleActionSpec;
import com.habitrain.core.api.role.v3.definition.RoleCompatibilityProfile;
import com.habitrain.core.api.role.v3.definition.RoleDefinition;
import com.habitrain.core.api.role.v3.definition.RoleEconomyProfile;
import com.habitrain.core.api.role.v3.definition.RoleFactionProfile;
import com.habitrain.core.api.role.v3.definition.RolePresentation;
import com.habitrain.core.api.role.v3.definition.RoleSpawnProfile;
import com.habitrain.core.api.role.v3.state.Persistence;
import com.habitrain.core.api.role.v3.state.ResetCause;
import com.habitrain.core.api.role.v3.state.RoleStateApi;
import com.habitrain.core.api.role.v3.state.RoleStateKey;
import com.habitrain.core.api.role.v3.state.RoleStateSpec;
import com.habitrain.core.api.role.v3.state.SyncPolicy;
import com.mojang.serialization.Codec;
import io.wifi.starrailexpress.api.SRERole;
import io.wifi.starrailexpress.api.registry.RoleBootstrap;
import io.wifi.starrailexpress.api.role.RoleRuntime;
import io.wifi.starrailexpress.contract.combat.PlayerEliminationEvents;
import io.wifi.starrailexpress.util.ShopEntry;
import net.fabricmc.fabric.api.entity.event.v1.ServerLivingEntityEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.ServerGamePacketListenerImpl;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.item.ItemStack;
import org.agmas.harpymodloader.events.ModdedRoleRemoved;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;

public final class Support implements RoleBootstrap {
    public static final RoleKey WATCH = RoleKey.of("probe_b", "watch");
    public static final ResourceLocation MARK = ResourceLocation.fromNamespaceAndPath("probe_b", "mark");
    static final String OFFER_ID = "refresh";
    static final String OFFER_ITEM = "minecraft:glow_berries";
    static final int OFFER_COST = 17;
    private static final int IDLE = 0, ARMED = 1, SPENT = 2;

    // Only an index for the tick and combat listeners. Both state slots belong to Core.
    private final Set<UUID> activeOwners = new HashSet<>();
    private final RoundTasks tasks = new RoundTasks();
    private RoleStateKey<Mark> link;
    private RoleStateKey<Integer> progress;

    @Override
    public boolean requiresClient() {
        return true;
    }

    @Override
    public void register(Context context) {
        RoleBindings bindings = context.service(RoleBindings.class);
        // An explicit catalog offer must have a matching callback, including vanilla items.
        ItemStack berries = new ItemStack(BuiltInRegistries.ITEM.get(ResourceLocation.parse(OFFER_ITEM)));
        ShopEntry refresh = new ShopEntry(OFFER_ID, berries, OFFER_COST, ShopEntry.Type.TOOL);
        bindings.bind(RoleDefinition.builder(WATCH)
                .presentation(RolePresentation.builder().color(0xFF48BFA1).moodType(SRERole.MoodType.REAL)
                        .nameKey("role.probe_b.watch.name").descriptionKey("role.probe_b.watch.intro")
                        .objectivesKey("role.probe_b.watch.goal").build())
                .faction(RoleFactionProfile.builder().innocent().build())
                .spawn(RoleSpawnProfile.builder().defaultMax(1).enableChance(100).needPlayerCount(4).build())
                .compatibility(RoleCompatibilityProfile.builder().canSeeCoin().build())
                .economy(RoleEconomyProfile.builder().entry(refresh).build())
                .maxSprintTime(100).build());
        link = bindings.state(RoleStateSpec.of("probe_b", "link", Mark.class).role(WATCH)
                .persistence(Persistence.ROUND).sync(SyncPolicy.NONE).defaultValue(() -> Mark.EMPTY)
                .resetOn(ResetCause.values()).build());
        progress = bindings.state(RoleStateSpec.of("probe_b", "progress", Integer.class).role(WATCH)
                .persistence(Persistence.ROUND).sync(SyncPolicy.OWNER).codec(Codec.INT)
                .defaultValue(() -> IDLE).resetOn(ResetCause.values()).build());
        bindings.action(RoleActionSpec.of(MARK).role(WATCH).maxBytes(16)
                .targetDecoder(ActionTargetCodec.PLAYER_UUID).requireTargetAlive(true)
                .handler(this::bind).build());
    }

    @Override
    public void onCommitted() {
        ServerLivingEntityEvents.AFTER_DAMAGE.register((entity, source, base, damage, blocked) -> {
            if (entity instanceof ServerPlayer player && Mark.successfulHit(damage, blocked)) {
                check(player.serverLevel().getServer(), player);
            }
        });
        ServerTickEvents.END_SERVER_TICK.register(server -> check(server, null));
        ServerLivingEntityEvents.AFTER_DEATH.register((entity, source) -> unlink(entity));
        PlayerEliminationEvents.AFTER_KILL.register(kill -> unlink(kill.victim()));
        ModdedRoleRemoved.EVENT.register((entity, role) -> unlink(entity));
        ServerPlayConnectionEvents.DISCONNECT.register((handler, server) ->
                tasks.enqueue(server, () -> unlink(server, handler)));
        MatchEvents.ROUND_ENDED.register((level, settlement) -> onServerThread(level.getServer(), this::endRound));
        ServerLifecycleEvents.SERVER_STOPPED.register(server -> onServerThread(server, this::endRound));
    }

    private RoleActionResult bind(RoleActionContext request) {
        MinecraftServer server = RoleRuntime.server();
        if (server == null || !server.isSameThread() || request.targetId() == null) {
            return RoleActionResult.reject(RoleActionResult.TARGET);
        }
        ServerPlayer owner = server.getPlayerList().getPlayer(request.playerId());
        ServerPlayer target = server.getPlayerList().getPlayer(request.targetId());
        MatchAssignment from = passenger(owner, true);
        MatchAssignment to = passenger(target, false);
        if (!Mark.canPair(from, to) || SkillTargetGuardApi.isServerTargetBlocked(owner, target.getUUID())) {
            return RoleActionResult.reject(RoleActionResult.TARGET);
        }
        RoleStateApi state = RoleStateApi.instance();
        Mark existing = state.getOrNull(link, owner);
        int now = server.getTickCount();
        if (existing != null && existing.active() && current(existing, now, owner,
                server.getPlayerList().getPlayer(existing.target().playerId()))) {
            return RoleActionResult.reject(RoleActionResult.COOLDOWN);
        }
        state.set(link, owner, Mark.bind(from, to, now, owner.connection, target.connection));
        activeOwners.add(owner.getUUID());
        state.set(progress, owner, ARMED);
        owner.sendSystemMessage(Component.translatable("message.probe_b.bound.owner"));
        target.sendSystemMessage(Component.translatable("message.probe_b.bound.target"));
        return RoleActionResult.success();
    }

    private static MatchAssignment passenger(ServerPlayer player, boolean owner) {
        if (player == null || player.connection == null || player.hasDisconnected()
                || !player.connection.isAcceptingMessages() || !C2SValidationGuards.isAliveSurvivalParticipant(player)) {
            return null;
        }
        RoleView view = RoleChangeApi.instance().current(player);
        if (view == null || view.role() == null || (owner && !WATCH.equals(view.role()))) return null;
        var role = RoleCatalogApi.instance().find(view.role()).orElse(null);
        if (role == null || role.profile().neutral() || role.profile().mafiaTeam()
                || !(role.profile().innocent() || role.profile().vigilanteTeam())) return null;
        return MatchStateApi.assignment(player).filter(assignment -> assignment.isRunningFor(player)).orElse(null);
    }

    private static boolean current(Mark mark, int now, ServerPlayer owner, ServerPlayer target) {
        return owner != null && target != null && mark.current(now, passenger(owner, true),
                passenger(target, false), owner.connection, target.connection);
    }

    /** A null hit is the tick sweep. A hit rechecks both assignments before committing. */
    private void check(MinecraftServer server, ServerPlayer hit) {
        if (!server.isSameThread() || activeOwners.isEmpty()) return;
        for (UUID id : List.copyOf(activeOwners)) {
            ServerPlayer owner = server.getPlayerList().getPlayer(id);
            Mark mark = currentLink(id, owner);
            if (mark == null || (hit != null && !mark.target().playerId().equals(hit.getUUID()))) continue;
            ServerPlayer target = server.getPlayerList().getPlayer(mark.target().playerId());
            if (!current(mark, server.getTickCount(), owner, target)) {
                close(owner, IDLE);
            } else if (hit != null && hit == target) {
                // Consume before sending any feedback, including the owner-only state update.
                close(owner, SPENT);
                owner.sendSystemMessage(Component.translatable("message.probe_b.triggered.owner"));
                target.sendSystemMessage(Component.translatable("message.probe_b.triggered.target"));
            }
        }
    }

    private Mark currentLink(UUID id, ServerPlayer owner) {
        if (owner == null) {
            activeOwners.remove(id);
            RoleStateApi.instance().reset(id, WATCH, ResetCause.MANUAL);
            return null;
        }
        Mark mark = RoleStateApi.instance().getOrNull(link, owner);
        if (mark != null && mark.active()) return mark;
        activeOwners.remove(id);
        return null;
    }

    private void unlink(Entity entity) {
        if (!(entity instanceof ServerPlayer player)) return;
        MinecraftServer server = player.serverLevel().getServer();
        ServerGamePacketListenerImpl connection = player.connection;
        onServerThread(server, () -> unlink(server, connection));
    }

    private void unlink(MinecraftServer server, ServerGamePacketListenerImpl connection) {
        if (!server.isSameThread() || server.isStopped() || activeOwners.isEmpty()) return;
        for (UUID id : List.copyOf(activeOwners)) {
            ServerPlayer owner = server.getPlayerList().getPlayer(id);
            Mark mark = currentLink(id, owner);
            if (mark != null && mark.involves(connection)) close(owner, IDLE);
        }
    }

    private void onServerThread(MinecraftServer server, Runnable action) {
        if (server.isSameThread()) action.run();
        else tasks.enqueue(server, () -> {
            if (server.isSameThread()) action.run();
        });
    }

    private void endRound() {
        tasks.endRound();
        activeOwners.clear();
    }

    private void close(ServerPlayer owner, int result) {
        activeOwners.remove(owner.getUUID());
        RoleStateApi state = RoleStateApi.instance();
        state.set(link, owner, Mark.EMPTY);
        state.set(progress, owner, result);
    }
}
