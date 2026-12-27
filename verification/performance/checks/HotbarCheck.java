package test;

import com.mojang.blaze3d.platform.Window;
import io.wifi.starrailexpress.client.gui.TrainHudChrome;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.rendering.v1.HudRenderCallback;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import org.lwjgl.opengl.GL11;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

/** Compare the original immediate path with managed drawing in one real GL context. */
public final class HotbarCheck implements ClientModInitializer {
    private boolean done;
    private static int submissions;

    public static void submitted() {
        submissions++;
    }

    private static final class Graphics extends GuiGraphics {
        boolean batch;
        int flushes;

        Graphics(Minecraft game) {
            super(game, game.renderBuffers().bufferSource());
        }

        @Override @SuppressWarnings("deprecation")
        public void drawManaged(Runnable commands) {
            if (batch) super.drawManaged(commands);
            else commands.run();
        }

        @Override public void flush() {
            flushes++;
            super.flush();
        }
    }

    @Override public void onInitializeClient() {
        HudRenderCallback.EVENT.register((gui, clock) -> {
            var game = Minecraft.getInstance();
            if (done || game.player == null || game.screen != null || game.getOverlay() != null) return;
            done = true;
            gui.flush();
            verify(game);
        });
    }

    private static void verify(Minecraft game) {
        MessageDigest pixels;
        try {
            pixels = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new AssertionError(e);
        }
        Window window = game.getWindow();
        int width = (int) Math.ceil(196 * window.getGuiScale());
        int height = (int) Math.ceil(36 * window.getGuiScale());
        if (width > window.getWidth() || height > window.getHeight()) throw new AssertionError("HUD clipped");
        var immediate = ByteBuffer.allocateDirect(width * height * 4);
        var managed = ByteBuffer.allocateDirect(immediate.capacity());
        var graphics = new Graphics(game);
        int original = game.player.getInventory().selected;
        var effect = game.options.screenEffectScale();
        double oldScale = effect.get();
        int before = 0, after = 0, cases = 0, uploads = 0;
        try {
            for (int mode = 0; mode < 4; mode++) {
                // Freeze the breathing animation only when comparing selection pixels.
                boolean selection = mode != 3;
                effect.set(selection ? 0.0 : 1.0);
                TrainHudChrome.setEmergencyBlackoutState(mode == 1 ? 1f : mode == 2 ? .55f : 0f,
                        mode == 3 ? .45f : 0f, mode == 2);
                for (int slot = 0; slot < 9; slot++) {
                    game.player.getInventory().selected = slot;
                    float scale = mode == 2 ? .875f : 1f;
                    before += draw(game, graphics, width, height, scale, selection, false, immediate);
                    after += draw(game, graphics, width, height, scale, selection, true, managed);
                    uploads += submissions;
                    int first = immediate.mismatch(managed);
                    if (first >= 0) throw new AssertionError("HUD differs: mode=" + mode + ", slot=" + slot
                            + ", pixel=" + first/4 + ", channel=" + first%4);
                    int background = immediate.getInt(0);
                    int changed = 0;
                    for (int i = 0; i < immediate.capacity(); i += 4) {
                        if (immediate.getInt(i) != background) changed++;
                    }
                    if (changed < 1000) throw new AssertionError("Blank or incomplete framebuffer");
                    pixels.update(managed.asReadOnlyBuffer());
                    cases++;
                }
            }
        } finally {
            game.player.getInventory().selected = original;
            effect.set(oldScale);
            TrainHudChrome.resetEmergencyBlackoutState();
        }
        try {
            Files.writeString(Path.of("hotbar.json"), "{\"pixelMatches\":" + cases
                    + ",\"immediateFlushes\":" + before + ",\"managedFlushes\":" + after
                    + ",\"meshSubmissions\":" + uploads
                    + ",\"sha256\":\"" + HexFormat.of().formatHex(pixels.digest()) + "\"}");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static int draw(Minecraft game, Graphics g, int width, int height, float scale,
                            boolean selection, boolean batch, ByteBuffer result) {
        g.fill(0, 0, 200, 40, 0xff26485a);
        g.batch = batch;
        g.flushes = 0;
        submissions = 0;
        g.pose().pushPose();
        try {
            g.pose().scale(scale, scale, 1);
            TrainHudChrome.renderTrainHotbar(g, game.font, 6, 6, 182, 22, game.player);
            if (selection) {
                TrainHudChrome.renderTrainHotbarSelection(g, 5 + game.player.getInventory().selected * 20, 5, 24, 23);
            }
        } finally {
            g.pose().popPose();
        }
        GL11.glReadPixels(0, game.getWindow().getHeight() - height, width, height, GL11.GL_RGBA,
                GL11.GL_UNSIGNED_BYTE, result);
        return g.flushes;
    }
}
