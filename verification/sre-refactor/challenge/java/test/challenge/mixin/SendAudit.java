package test.challenge.mixin;

import com.habitrain.core.network.RoleStateSyncPayload;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import test.challenge.ChallengeServer;

@Mixin(value = RoleStateSyncPayload.class, remap = false)
abstract class SendAudit {
    @Inject(method = "write", at = @At("HEAD"))
    private void observe(CallbackInfo info) {
        ChallengeServer.sent((RoleStateSyncPayload) (Object) this);
    }
}
