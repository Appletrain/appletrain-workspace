package io.wifi.starrailexpress.api.registry;

import io.wifi.starrailexpress.api.SRERole;
import net.minecraft.server.level.ServerPlayer;

/** Exercise the same package-private request used by a skill. */
public final class RoleRequestProbe {
    private RoleRequestProbe() {}
    public static boolean quarantined(net.minecraft.resources.ResourceLocation id) {
        var registry = SreRoleRegistries.ROLE_SKILL_HANDLER;
        return SreRoleRegistries.resolve(registry, id) == null
                && (!registry.containsKey(id) || SreRoleRegistries.provenanceOf(registry, id).startsWith("QUARANTINED"));
    }
    public static RoleActionContext.RoleChangeOutcome request(ServerPlayer target, SRERole next) {
        return RoleChanges.request(target, next.identifier(), "commit-probe");
    }
}
