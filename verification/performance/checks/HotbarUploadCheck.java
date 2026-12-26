package test.counter;

import com.mojang.blaze3d.vertex.BufferUploader;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import test.HotbarCheck;

/** Named development client only. Count actual mesh submissions in the controlled draws. */
@Mixin(value = BufferUploader.class, remap = false)
abstract class HotbarUploadCheck {
    @Inject(method = "drawWithShader", at = @At("HEAD"), require = 1)
    private static void onSubmit(CallbackInfo ci) {
        HotbarCheck.submitted();
    }
}
