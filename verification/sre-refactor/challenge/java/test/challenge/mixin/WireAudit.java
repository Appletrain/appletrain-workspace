package test.challenge.mixin;

import com.habitrain.core.network.RoleStateSyncPayload;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import test.challenge.ChallengeClient;

/** The verifier only observes the data before session or cache filtering. */
@Mixin(value = RoleStateSyncPayload.class, remap = false)
abstract class WireAudit {
    @Inject(method = "<init>", at = @At("RETURN"))
    private void decoded(CallbackInfo info) {
        ChallengeClient.wire((RoleStateSyncPayload) (Object) this);
    }
}
