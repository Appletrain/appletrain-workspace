package probe.a;

import com.habitrain.core.api.match.MatchAssignment;
import com.habitrain.core.api.match.MatchStateApi;
import com.habitrain.core.api.role.v3.RoleBindings;
import com.habitrain.core.api.role.v3.RoleKey;
import com.habitrain.core.api.role.v3.behavior.RoleCombatHooks;
import com.habitrain.core.api.role.v3.behavior.RoleHookContext;
import com.habitrain.core.api.role.v3.behavior.RoleHooks;
import com.habitrain.core.api.role.v3.behavior.RoleTickHooks;
import com.habitrain.core.api.role.v3.behavior.RoleScope;
import com.habitrain.core.api.role.v3.definition.*;
import com.habitrain.core.api.role.v3.skill.RoleSkillSpec;
import com.habitrain.core.api.role.v3.state.*;
import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.registry.RoleBootstrap;
import io.wifi.starrailexpress.cca.SREAbilityPlayerComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.contract.match.PlayerParticipation;
import io.wifi.starrailexpress.util.ShopEntry;
import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.entity.event.v1.ServerEntityWorldChangeEvents;
import net.fabricmc.fabric.api.event.Event;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.Items;

import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;

/** One timed mark per observer. The set of historical identities never crosses the wire. */
public final class Observer implements ModInitializer, RoleBootstrap, RoleCombatHooks, RoleTickHooks {
    static final RoleKey ROLE = RoleKey.of("probe_a", "watch");
    static final RoleStateKey<ObserverView> VIEW = key("progress", ObserverView.class);
    private static final RoleStateKey<History> HISTORY = key("history", History.class);
    private static final ResourceLocation MARK = ResourceLocation.parse("probe_a:mark");

    private record History(Set<UUID> seen, MatchAssignment holder, MatchAssignment target, long deadline) {
        static final History EMPTY = new History(Set.of(), null, null, 0);

        boolean active(ServerPlayer player) {
            if (target == null || player.level().getGameTime() >= deadline || !holder.isRunningFor(player)) return false;
            var marked = player.serverLevel().getServer().getPlayerList().getPlayer(target.playerId());
            return target.isRunningFor(marked) && marked.level() == player.level()
                    && alive(marked) && alive(player);
        }

        History withoutMark() {
            return new History(seen, holder, null, 0);
        }
    }

    private static <T> RoleStateKey<T> key(String path, Class<T> type) {
        return new RoleStateKey<>(ResourceLocation.fromNamespaceAndPath("probe_a", path), ROLE, type);
    }

    @Override public boolean requiresClient() { return true; }

    // Fabric initializes this listener once, independently of role registration and data reloads.
    @Override public void onInitialize() {
        var changed = ServerEntityWorldChangeEvents.AFTER_PLAYER_CHANGE_WORLD;
        var revoke = ROLE.location().withPath("revoke_before_resync");
        changed.addPhaseOrdering(revoke, Event.DEFAULT_PHASE);
        changed.register(revoke, (traveller, origin, destination) -> {
            // PLAYER slots span dimensions. Revoke the old assignment before the owner resync.
            var states = RoleStateApi.instance();
            var history = states.getOrNull(HISTORY, traveller);
            if (history != null && !history.seen().isEmpty()) {
                states.reset(traveller, ROLE, ResetCause.ROLE_LOST);
                SREAbilityPlayerComponent.KEY.get(traveller).setSkillCooldown(MARK, 0);
            }
            for (var player : origin.players()) {
                var other = states.getOrNull(HISTORY, player);
                if (other != null && other.target() != null && other.target().playerId().equals(traveller.getUUID())) {
                    update(player, other.withoutMark());
                }
            }
        });
    }

    @Override public void register(Context context) {
        var bindings = context.service(RoleBindings.class);
        bindings.state(RoleStateSpec.of(HISTORY.id(), History.class).role(ROLE).defaultValue(() -> History.EMPTY)
                .sync(SyncPolicy.NONE).resetOn(ResetCause.ROLE_LOST, ResetCause.ROUND_END, ResetCause.ROUND_START).build());
        bindings.state(RoleStateSpec.of(VIEW.id(), ObserverView.class).role(ROLE).defaultValue(() -> ObserverView.EMPTY)
                .sync(SyncPolicy.OWNER).codec(ObserverView.CODEC)
                .resetOn(ResetCause.ROLE_LOST, ResetCause.ROUND_END, ResetCause.ROUND_START).build());
        context.registerWinPredicate(VIEW.id(), ctx -> {
            ServerPlayer player = ctx.player();
            var history = RoleStateApi.instance().getOrNull(HISTORY, player);
            return history != null && history.seen().size() >= 2 && history.holder() != null
                    && history.holder().isRunningFor(player) && observer(player);
        });
        var skill = RoleSkill.skill(MARK, "skill.probe_a.mark", ctx -> mark(ctx.player(), ctx.target()))
                .withTarget().cooldownTicks(200).announceToSelf().build();
        bindings.bind(RoleDefinition.builder(ROLE)
                .presentation(RolePresentation.builder().build()).faction(RoleFactionProfile.builder().innocent().build())
                .spawn(RoleSpawnProfile.builder().build()).compatibility(RoleCompatibilityProfile.builder().build())
                .maxSprintTime(100).skill(RoleSkillSpec.of(skill))
                .economy(new RoleEconomyProfile(List.of(offer("refresh", 100), offer("extend", 500)))).build());
        // Expiry and revocation must also run after the last observer has left the role.
        bindings.hooks(ROLE, RoleScope.ROUND_PRESENT, RoleHooks.builder().combat(this).tick(this).build());
    }

    private static boolean alive(ServerPlayer player) {
        return player != null && player.isAlive() && !player.isSpectator() && PlayerParticipation.isActive(player);
    }

    private static boolean observer(ServerPlayer player) {
        return alive(player) && assigned(player);
    }

    private static boolean assigned(ServerPlayer player) {
        var role = SREGameWorldComponent.KEY.get(player.level()).getRole(player);
        return role != null && ROLE.location().equals(role.identifier());
    }

    private static boolean mark(ServerPlayer player, UUID id) {
        if (id == null || player.getUUID().equals(id) || !observer(player)) return false;
        var target = player.serverLevel().getServer().getPlayerList().getPlayer(id);
        if (!alive(target) || target.level() != player.level() || player.distanceToSqr(target) > 64) return false;
        var holder = MatchStateApi.assignment(player).orElse(null);
        var assignment = MatchStateApi.assignment(target).orElse(null);
        if (holder == null || assignment == null || !holder.isRunningFor(player) || !assignment.isRunningFor(target)
                || !holder.round().equals(assignment.round())) return false;
        var previous = RoleStateApi.instance().get(HISTORY, player);
        var seen = new HashSet<>(previous.seen());
        if (previous.holder() != null && !holder.equals(previous.holder())) seen.clear();
        seen.add(id);
        update(player, new History(Set.copyOf(seen), holder, assignment, player.level().getGameTime() + 100));
        return true;
    }

    private static void update(ServerPlayer player, History history) {
        var states = RoleStateApi.instance();
        states.set(HISTORY, player, history);
        String target = history.target() == null ? "" : history.target().playerId().toString();
        states.set(VIEW, player, new ObserverView(history.seen().size(), target, history.deadline()));
    }

    private static ShopEntry offer(String id, int cost) {
        return new ShopEntry(id, Items.CLOCK.getDefaultInstance(), cost, ShopEntry.Type.TOOL) {
            @Override public int getPurchaseCooldownTicks() { return 0; }

            @Override public boolean onBuy(Player buyer) {
                if (!(buyer instanceof ServerPlayer player) || !observer(player)) return false;
                var state = RoleStateApi.instance().get(HISTORY, player);
                if ("extend".equals(id)) {
                    if (!state.active(player)) return false;
                    update(player, new History(state.seen(), state.holder(), state.target(), state.deadline() + 50));
                } else {
                    var ability = SREAbilityPlayerComponent.KEY.get(player);
                    if (ability.getSkillState(MARK).cooldown <= 0) return false;
                    ability.setSkillCooldown(MARK, 0);
                }
                return true;
            }
        };
    }

    @Override public void onServerTick(MinecraftServer server, RoleHookContext context) {
        for (var player : server.getPlayerList().getPlayers()) {
            var history = RoleStateApi.instance().getOrNull(HISTORY, player);
            if (history == null || history.seen().isEmpty()) continue;
            // Silent native role-table writes have no v3 lifecycle callback.
            if (!assigned(player)) {
                RoleStateApi.instance().reset(player, ROLE, ResetCause.ROLE_LOST);
            } else if (history.target() != null && !history.active(player)) {
                update(player, history.withoutMark());
            }
        }
    }

    @Override public void onAnyDeath(ServerPlayer dead, ResourceLocation reason, RoleHookContext context) {
        for (var player : dead.serverLevel().players()) {
            var history = RoleStateApi.instance().getOrNull(HISTORY, player);
            if (history == null || history.holder() == null) continue;
            if (player == dead) {
                update(player, new History(history.seen(), null, null, 0));
            } else if (history.target() != null && history.target().playerId().equals(dead.getUUID())) {
                update(player, history.withoutMark());
            }
        }
    }
}
