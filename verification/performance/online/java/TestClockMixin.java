package io.wifi.starrailexpress.game.timing;

import io.wifi.starrailexpress.game.ProbeClock;
import net.minecraft.gametest.framework.GameTestServer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(GameTestServer.class)
abstract class TestClockMixin {
    @Inject(method = "waitUntilNextTick", at = @At("RETURN"))
    private void probe$pace(CallbackInfo ci) {
        ProbeClock.waitAfterTick(((GameTestServer)(Object)this).getTickCount());
    }
}
