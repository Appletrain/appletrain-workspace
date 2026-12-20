package test.challenge.mixin;

import net.minecraft.client.gui.Font;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.network.chat.Component;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import test.challenge.HudFrames;

/** Observe the completed draw instead of invoking a widget from the test. */
@Mixin(GuiGraphics.class)
abstract class HudAudit {
    @Inject(method = "drawString(Lnet/minecraft/client/gui/Font;Lnet/minecraft/network/chat/Component;III)I",
            at = @At("RETURN"))
    private void drawn(Font font, Component text, int x, int y, int color, CallbackInfoReturnable<Integer> result) {
        HudFrames.drawn(text, x, y, result.getReturnValueI());
    }
}
