package test.challenge;

import com.google.gson.JsonParser;
import com.habitrain.core.api.role.v3.state.StateScope;
import com.habitrain.core.client.role.RoleStateClientCache;
import io.wifi.starrailexpress.api.RoleMethodDispatcher;
import io.wifi.starrailexpress.api.registry.RoleAssets;
import net.fabricmc.fabric.api.client.rendering.v1.HudRenderCallback;
import net.minecraft.client.Minecraft;
import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.contents.TranslatableContents;

import java.nio.charset.StandardCharsets;

import static test.challenge.ChallengeClient.check;

/** Client-thread observations of the public sample, with the two players taking turns as owner. */
public final class HudFrames {
    private static final String PREFIX = "hud." + Discovery.observer() + ".";
    private static String expected;
    private static boolean owner;
    private static int ticks;
    private static long progressTick, initial, latest;
    private static int frames, roleFrames, boundFrames, visibleFrames, draws, timers;
    private static int worldFrames;
    private static long firstRemaining, lastRemaining;

    static void initialize() {
        net.fabricmc.fabric.api.client.rendering.v1.WorldRenderEvents.END.register(context -> {
            if (expected != null) worldFrames++;
        });
        HudRenderCallback.EVENT.register((graphics, time) -> {
            if (expected == null) return;
            frames++;
            var client = Minecraft.getInstance();
            if (client.player == null || client.level == null) return;
            var role = RoleMethodDispatcher.getCurrentRole(client.player);
            if (role == null || !ChallengeClient.ROLE.location().equals(role.identifier())) return;
            roleFrames++;
            var asset = RoleAssets.get(role.identifier());
            if (asset == null || !role.identifier().equals(asset.hud())) return;
            boundFrames++;
            if (!client.player.isSpectator() && !client.options.hideGui) visibleFrames++;
        });
    }

    static void begin(String step, boolean first) {
        if (!step.equals("clean") && !step.equals("marked") && !step.equals("swap_marked")) return;
        check(expected == null, "Unfinished HUD observation");
        expected = step;
        ticks = worldFrames = 0;
        frames = roleFrames = boundFrames = visibleFrames = draws = timers = 0;
        firstRemaining = lastRemaining = -1;
        progressTick = initial = latest = -1;
        owner = step.equals("swap_marked") ? !first : first;
    }

    public static void drawn(Component text, int x, int y, int endX) {
        if (!(text.getContents() instanceof TranslatableContents value) || !value.getKey().startsWith(PREFIX)) return;
        var client = Minecraft.getInstance();
        check(client.player != null && client.level != null && !client.player.isSpectator() && !client.options.hideGui,
                "Unexpected observer HUD");
        var id = client.player.getUUID();
        var payload = RoleStateClientCache.forSlot(ChallengeClient.PROGRESS, ChallengeClient.ROLE, StateScope.PLAYER, null, id);
        check(payload != null && id.equals(payload.ownerPlayerId()) && payload.encoded() != null, "HUD without owner slot");
        check(endX > x && x == 8 && net.minecraft.locale.Language.getInstance().has(value.getKey())
                && value.getArgs().length == 1 && value.getArgs()[0] instanceof Number, "Invalid HUD text");
        var state = JsonParser.parseString(new String(payload.encoded(), StandardCharsets.UTF_8)).getAsJsonObject();
        long now = client.level.getGameTime();
        long actual = ((Number) value.getArgs()[0]).longValue();
        if (expected != null) check(owner, "Private HUD on peer");
        if (value.getKey().equals(PREFIX + "progress")) {
            check(y == 32 && actual == state.get("count").getAsInt(), "Incorrect drawn progress");
            if (expected != null && actual == 1) {
                progressTick = now;
                lastRemaining = state.get("until").getAsLong() - now;
                if (draws++ == 0) firstRemaining = lastRemaining;
            }
        } else {
            long remaining = state.get("until").getAsLong() - now;
            check(value.getKey().equals(PREFIX + "remaining") && y == 44 && remaining > 0
                    && !state.get("current").getAsString().isEmpty() && actual == (remaining + 19) / 20,
                    "Incorrect drawn countdown");
            if (expected != null) timers++;
            if (expected != null && progressTick == now && actual <= 5) {
                if (initial < 0) initial = actual;
                latest = actual;
            }
        }
    }

    static boolean pending() {
        if (expected == null) return false;
        if (expected.equals("clean")) {
            // Wait for both installed clients to produce real gameplay frames before starting the 100-tick mark.
            // Do not require the widget here. The unbound asset control must reach the mark and fail on the draw.
            boolean ready = frames >= 3 && (!owner || roleFrames >= 3);
            if (!ready && ++ticks <= 300) return true;
            var client = Minecraft.getInstance();
            ChallengeClient.note("readyFrames=" + frames + " role=" + roleFrames + " world=" + worldFrames
                    + " hidden=" + client.options.hideGui + " noRender=" + client.noRender
                    + " screen=" + (client.screen != null) + " ticks=" + ticks);
            check(ready, "No gameplay HUD frames before mark");
        } else if (owner) {
            boolean observed = initial > latest && latest > 0;
            if (!observed && ++ticks <= 50) return true;
            ChallengeClient.note("frames=" + frames + " role=" + roleFrames + " bound=" + boundFrames
                    + " visible=" + visibleFrames + " draws=" + draws + " timers=" + timers
                    + " first=" + firstRemaining + " last=" + lastRemaining + " ticks=" + ticks);
            check(observed, "Missing rendered progress or countdown at " + expected);
            ChallengeClient.note("hud=" + expected + " progress=1 seconds=" + initial + "->" + latest);
        }
        expected = null;
        return false;
    }
}
