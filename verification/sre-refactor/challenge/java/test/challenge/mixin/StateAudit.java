package test.challenge.mixin;

import com.habitrain.core.client.role.RoleStateClientCache;
import com.habitrain.core.network.RoleStateSyncPayload;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import test.challenge.ChallengeClient;

/** Separate test JVM only. Observe decoded fields before any cache filtering. */
@Mixin(value = RoleStateClientCache.class, remap = false)
abstract class StateAudit {
    @Inject(method = "accept", at = @At("HEAD"))
    private static void observe(RoleStateSyncPayload packet, CallbackInfo ignored) {
        ChallengeClient.inspect(packet);
    }
}
