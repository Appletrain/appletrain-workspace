package io.wifi.starrailexpress.api.registry;

import net.minecraft.core.component.DataComponentType;
import net.minecraft.resources.ResourceLocation;

/**
 * Custom Fabric Entrypoint declared under "entrypoints": { "sre:role_bootstrap": [ "..." ] }
 * in fabric.mod.json. Both L1 built-in modules (starrailexpress, noellesroles, stupid_express)
 * and L3/L4 addons register their capabilities and skill handlers exclusively through this contract.
 */
@FunctionalInterface
public interface RoleBootstrap {

    void register(Context context);

    interface Context {
        <T> DataComponentType<T> registerComponentType(ResourceLocation id, DataComponentType<T> type);

        SreRoleRegistries.RoleSkillHandler registerSkillHandler(
            ResourceLocation id,
            SreRoleRegistries.RoleSkillHandler handler
        );

        SreRoleRegistries.RoleWinPredicate registerWinPredicate(
            ResourceLocation id,
            SreRoleRegistries.RoleWinPredicate predicate
        );
    }
}
