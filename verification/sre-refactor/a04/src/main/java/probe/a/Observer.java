package probe.a;

import com.habitrain.core.api.role.v3.RoleBindings;
import com.habitrain.core.api.role.v3.RoleKey;
import com.habitrain.core.api.role.v3.definition.*;
import com.habitrain.core.api.role.v3.skill.RoleSkillSpec;
import com.habitrain.core.api.role.v3.state.*;
import com.mojang.serialization.Codec;
import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.registry.RoleBootstrap;
import io.wifi.starrailexpress.contract.match.PlayerParticipation;
import io.wifi.starrailexpress.util.ShopEntry;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.Items;

import java.util.List;

public final class Observer implements RoleBootstrap {
    static final RoleKey ROLE = RoleKey.of("probe_a", "watch");
    static final RoleStateKey<Integer> COUNT = new RoleStateKey<>(ResourceLocation.parse("probe_a:progress"), ROLE, Integer.class);

    @Override public boolean requiresClient() { return true; }

    @Override public void register(Context context) {
        var bindings = context.service(RoleBindings.class);
        bindings.state(RoleStateSpec.of(COUNT.id(), Integer.class).role(ROLE).defaultValue(() -> 0)
                .sync(SyncPolicy.OWNER).codec(Codec.INT).resetOn(ResetCause.ROLE_LOST, ResetCause.ROUND_END).build());
        context.registerWinPredicate(COUNT.id(), ctx -> RoleStateApi.instance().get(COUNT, ctx.player()) >= 2);
        var skill = RoleSkill.skill(ResourceLocation.parse("probe_a:mark"), "skill.probe_a.mark", ctx -> {
            var player = ctx.player();
            var target = ctx.target() == null ? null : player.serverLevel().getPlayerByUUID(ctx.target());
            if (target == null || target == player || !PlayerParticipation.isActive(player)
                    || !PlayerParticipation.isActive(target) || player.distanceToSqr(target) > 64) return false;
            var states = RoleStateApi.instance();
            states.set(COUNT, player, states.get(COUNT, player) + 1);
            return true;
        }).withTarget().cooldownTicks(200).announceToSelf().build();
        bindings.bind(RoleDefinition.builder(ROLE)
                .presentation(RolePresentation.builder().build()).faction(RoleFactionProfile.builder().innocent().build())
                .spawn(RoleSpawnProfile.builder().build()).compatibility(RoleCompatibilityProfile.builder().build())
                .maxSprintTime(100).skill(RoleSkillSpec.of(skill))
                .economy(new RoleEconomyProfile(List.of(
                        new ShopEntry(Items.CLOCK.getDefaultInstance(), 100, ShopEntry.Type.TOOL),
                        new ShopEntry(Items.CLOCK.getDefaultInstance(), 500, ShopEntry.Type.TOOL))))
                .build());
    }
}
