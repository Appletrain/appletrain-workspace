package io.wifi.starrailexpress.game;

import com.habitrain.core.api.role.v3.RoleBehaviorBootstrap;
import com.habitrain.core.api.role.v3.RoleBindings;
import com.habitrain.core.api.role.v3.RoleKey;
import com.habitrain.core.api.role.v3.state.RoleStateApi;
import com.habitrain.core.api.role.v3.state.RoleStateKey;
import com.habitrain.core.api.role.v3.state.RoleStateSpec;
import com.habitrain.core.role.extension.RoleExtensionRegistry;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.NormalRole;
import io.wifi.starrailexpress.api.SRERole;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.api.registry.RoleBootstrap;
import io.wifi.starrailexpress.api.registry.RolePacks;
import io.wifi.starrailexpress.api.registry.RoleRequestProbe;
import io.wifi.starrailexpress.api.registry.RoleInteractions;
import io.wifi.starrailexpress.api.registry.SreRoleRegistries;
import net.fabricmc.fabric.api.event.registry.RegistryEntryAddedCallback;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;

/** All failure fixtures belong to the test mod. No game provider or production data is patched. */
public final class RegistrationProbe {
    private static final String MOD = "appletrain_core_acceptance";
    private static SRERole retained, missing, failed, later;
    private static RoleStateKey<Integer> occupied, fresh, rejected;
    private static RoleStateKey<Integer> partial;
    private static final ResourceLocation FIRST = ResourceLocation.fromNamespaceAndPath(MOD, "first_handler");
    private static final ResourceLocation LAST = ResourceLocation.fromNamespaceAndPath(MOD, "last_handler");
    private static int notified;
    static boolean failActivation;

    private static SRERole role(String name) {
        return new NormalRole(ResourceLocation.fromNamespaceAndPath(MOD, name), 0xffffff, true, false,
                SRERole.MoodType.REAL, 20, false);
    }

    private static RoleStateSpec<Integer> state(String name, SRERole role) {
        return RoleStateSpec.of(MOD, name, Integer.class).role(RoleKey.of(role.identifier())).build();
    }

    public static final class AFirst implements RoleBehaviorBootstrap {
        @Override public void register(RoleBindings bindings) {
            retained = bindings.bind(role("retained"));
            missing = bindings.bind(role("missing").setMafiaTeam(true));
            rejected = bindings.state(state("bad_data", missing));
            occupied = bindings.state(state("occupied", retained));
        }
        @Override public void onCommitted() {
            notified++;
            throw new IllegalStateException("deliberate post-commit failure");
        }
    }

    public static final class BDuplicate implements RoleBootstrap {
        @Override public void register(Context context) { context.bindBehavior(role("retained")); }
    }

    public static final class CFailed implements RoleBehaviorBootstrap {
        @Override public void register(RoleBindings bindings) {
            failed = bindings.bind(role("failed").setMafiaTeam(true));
            fresh = bindings.state(state("fresh", failed));
            bindings.state(state("occupied", retained));
        }
    }

    public static final class CPartial implements RoleBootstrap {
        @Override public void register(Context context) {
            RegistryEntryAddedCallback.event(SreRoleRegistries.ROLE_SKILL_HANDLER).register((index, id, handler) -> {
                if (LAST.equals(id)) throw new IllegalStateException("deliberate native registry fault");
            });
            partial = context.service(RoleBindings.class).state(state("partial", retained));
            context.registerAcceptedUse(FIRST, player -> true, (player, hand, stack, hit) -> {});
            context.registerSkillHandler(FIRST, ignored -> true);
            context.registerSkillHandler(LAST, ignored -> true);
        }
    }

    public static final class DLater implements RoleBehaviorBootstrap {
        @Override public void register(RoleBindings bindings) {
            later = bindings.bind(new NormalRole(ResourceLocation.fromNamespaceAndPath(MOD, "later"),
                    0xffffff, true, false, SRERole.MoodType.REAL, 20, false) {
                @Override public SRERole setInitialCoinCount(int coins) {
                    super.setInitialCoinCount(coins);
                    if (failActivation && defaultEnableNeedPlayerCount == 9) {
                        failActivation = false;
                        throw new IllegalStateException("deliberate activation failure");
                    }
                    return this;
                }
            });
        }
        @Override public void onCommitted() { notified++; }
    }

    static void verify(GameTestHelper helper) {
        var registry = RoleExtensionRegistry.INSTANCE;
        var states = RoleStateApi.instance();
        helper.assertTrue(notified == 2 && TMMRoles.getRole(retained.identifier()) == retained
                && TMMRoles.getRole(later.identifier()) == later && registry.getManagedRoles().get(retained.identifier()) == retained,
                "Post-commit failure or duplicate evicted a valid role");
        for (var role : java.util.List.of(missing, failed)) {
            var id = role.identifier();
            var diag = RolePacks.diagnostics().get(id);
            helper.assertTrue(TMMRoles.getRole(id) == null && !registry.getManagedRoles().containsKey(id)
                    && !TMMRoles.CACHE.MAFIA_ROLES.contains(role) && diag != null && "INVALID".equals(diag.status()),
                    "Invalid behavior leaked " + id + " " + diag);
        }
        helper.assertTrue(states.spec(fresh) == null && states.spec(rejected) == null && states.spec(occupied) != null,
                "Invalid state transaction");
        helper.assertTrue(states.spec(partial) == null && !RoleInteractions.hasUse(FIRST)
                && SreRoleRegistries.ROLE_SKILL_HANDLER.containsKey(FIRST)
                && RoleRequestProbe.quarantined(FIRST) && RoleRequestProbe.quarantined(LAST),
                "Partially written registry entries remained executable");
        SRE.LOGGER.info("[acceptance] provider rollback, descriptor and notification isolation passed");
        CatalogCommitProbe.verify(helper, later);
    }
}
