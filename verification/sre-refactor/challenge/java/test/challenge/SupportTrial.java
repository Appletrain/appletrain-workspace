package test.challenge;

import com.habitrain.core.api.role.v3.RoleChangeApi;
import com.habitrain.core.api.role.v3.RoleChangeCause;
import com.habitrain.core.api.role.v3.RoleKey;
import com.habitrain.core.api.role.v3.action.RoleActionApi;
import io.wifi.starrailexpress.api.TMMRoles;
import net.fabricmc.fabric.api.entity.event.v1.ServerLivingEntityEvents;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.Items;
import org.agmas.noellesroles.init.ModEffects;

import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

import static test.challenge.ChallengeServer.*;

/** Drive vanilla hurt, never invoke the support provider or its event listener directly. */
final class SupportTrial implements ChallengeServer.Trial {
    private static final ResourceLocation MARK = ResourceLocation.parse("probe_b:mark");
    private final ChallengeServer run;
    private int stage = -1, sequence = 100, hits, vetoes, boundAt, oldEntity;
    private UUID oldId;
    private boolean deny;

    SupportTrial(ChallengeServer run) {
        this.run = run;
        ServerLivingEntityEvents.ALLOW_DAMAGE.register((entity, source, amount) -> {
            if (!deny || entity != run.second) return true;
            vetoes++;
            return false;
        });
        ServerLivingEntityEvents.AFTER_DAMAGE.register((entity, source, base, amount, blocked) -> {
            if (entity instanceof ServerPlayer) hits++;
        });
    }

    static int value(ServerPlayer owner) {
        return slot(owner, "probe_b:progress").getAsInt();
    }

    static void purchase(ChallengeServer run, ServerPlayer player) {
        int before = player.getInventory().countItem(Items.GLOW_BERRIES);
        run.buy(player, B, "refresh", 17, 17);
        check(player.getInventory().countItem(Items.GLOW_BERRIES) == before + 1, "Wrong item from support offer");
    }

    static void crossCheck(ChallengeServer run, ServerPlayer owner, ServerPlayer target) {
        check(value(owner) == 1 && value(target) == 0, "Wrong owner for support binding");
        run.buy(owner, A, "refresh", 100, 0);
        purchase(run, owner);
        check(value(owner) == 1, "Purchase consumed support");
        damage(target, true);
        check(value(owner) == 2, "Cross-package hit did not trigger support");
    }

    private static void damage(ServerPlayer player, boolean expected) {
        player.invulnerableTime = 0;
        player.removeEffect(ModEffects.SAFE_TIME);
        float before = player.getHealth();
        boolean success = player.hurt(player.damageSources().generic(), 1.0f);
        note("hurt=" + success + " hp=" + before + "->" + player.getHealth());
        check(success == expected && (expected ? player.getHealth() < before : player.getHealth() == before),
                "Unexpected damage outcome");
    }

    private int tick() { return run.world.getServer().getTickCount(); }

    private void bind(ServerPlayer owner, ServerPlayer target, boolean expected) {
        var id = target.getUUID();
        var bytes = ByteBuffer.allocate(16).putLong(id.getMostSignificantBits()).putLong(id.getLeastSignificantBits()).array();
        var result = RoleActionApi.instance().receiveC2S(owner, MARK, bytes, sequence++);
        note("supportAction=" + result.ok() + " reason=" + result.reasonKey());
        check(result.ok() == expected, "Unexpected support action result " + result.reasonKey());
        if (expected) {
            check(value(owner) == 1, "Missing binding");
            boundAt = tick();
        }
    }

    private void start(boolean reverse) {
        var support = TMMRoles.getRole(B);
        run.start(reverse ? TMMRoles.CIVILIAN : support, reverse ? support : TMMRoles.CIVILIAN);
        check(value(run.first) == 0 && value(run.second) == 0, "Stale support state on start");
    }

    private void change(ServerPlayer player) {
        var role = player == run.first ? TMMRoles.CIVILIAN : TMMRoles.VIGILANTE;
        var result = RoleChangeApi.instance().transform(player, RoleKey.of(role.identifier()), RoleChangeCause.OTHER);
        check(result.success() && run.game.isRole(player, role), "Conversion refused " + result);
    }

    private void leave(String step) {
        oldEntity = run.first.getId();
        oldId = run.first.getUUID();
        run.send(step);
    }

    private boolean back(String step) {
        if (run.first.getId() == oldEntity || !Files.exists(Path.of("../pair_one/reconnected-" + step))) return false;
        check(oldId.equals(run.first.getUUID()) && run.first.isSpectator(), "Identity or rejoin mode changed");
        check(run.waitOfflineUntil == 0 && value(run.first) == 0 && value(run.second) == 0, "Link survived rejoin");
        return true;
    }

    @Override public boolean advance() throws Exception {
        var a = run.first;
        var b = run.second;
        var c = run.third;
        switch (stage) {
            case -1 -> {
                start(false);
                run.send("g_initial");
            }
            case 0 -> run.send("g_cast");
            case 1 -> {
                if (value(a) == 0) return false;
                check(value(a) == 1 && value(b) == 0, "Wrong authorized player");
                run.send("g_bound");
            }
            case 2 -> {
                bind(a, c, false);
                bind(b, a, false);
                int prior = hits;
                deny = true;
                damage(b, false);
                deny = false;
                note("cancel vetoes=" + vetoes + " hits=" + (hits - prior) + " state=" + value(a));
                check(vetoes == 1, "Ordinary damage did not reach veto listener");
                check(hits == prior && value(a) == 1, "Cancellation consumed mark");
                damage(c, true);
                check(hits == prior + 1 && value(a) == 1, "Unrelated target consumed mark");
                run.send("g_cancelled");
            }
            case 3 -> {
                int prior = hits;
                damage(b, true);
                check(hits == prior + 1 && value(a) == 2, "First hit did not consume exactly once");
                damage(b, true);
                check(hits == prior + 2 && value(a) == 2, "Second or recursive hit");
                purchase(run, a);
                check(value(a) == 2, "Offer changed support state");
                run.send("g_spent");
            }
            case 4 -> {
                bind(a, b, true);
                run.send("g_timed");
            }
            case 5 -> {
                if (tick() - boundAt < 79) return false;
                check(tick() - boundAt == 79 && value(a) == 1, "Premature expiry");
                note("t=79 live");
            }
            case 6 -> {
                check(tick() - boundAt == 80, "Skipped expiry tick");
                damage(b, true);
                check(value(a) == 0, "Expired hit consumed mark");
                note("t=80 expired");
                run.send("g_expired");
            }
            case 7 -> {
                bind(a, c, true);
                damage(c, true);
                check(value(a) == 2, "Third participant did not trigger");
                run.send("g_other_hit");
            }
            case 8 -> {
                bind(a, b, true);
                change(b);
            }
            case 9 -> {
                check(value(a) == 0, "Target changed roles");
                damage(b, true);
                check(value(a) == 0, "Target role change revived link");
                run.send("g_target_changed");
            }
            case 10 -> {
                bind(a, c, true);
                change(a);
            }
            case 11 -> {
                check(value(a) == 0, "Owner changed roles");
                bind(a, c, false);
                run.send("g_owner_changed");
            }
            case 12 -> {
                run.finish();
                start(false);
            }
            case 13 -> {
                bind(a, b, true);
                run.kill(b);
            }
            case 14 -> {
                check(value(a) == 0, "Target elimination");
                run.send("g_target_dead");
            }
            case 15 -> {
                bind(a, c, true);
                run.kill(a);
            }
            case 16 -> {
                check(value(a) == 0, "Owner elimination");
                run.send("g_owner_dead");
            }
            case 17 -> {
                run.finish();
                start(false);
            }
            case 18 -> {
                bind(a, b, true);
                leave("g_owner_leave");
            }
            case 19 -> {
                if (!back("g_owner_leave")) return false;
                damage(b, true);
                check(value(a) == 0, "Owner came back with a live link");
                run.send("g_rejoined");
            }
            case 20 -> {
                run.finish();
                start(true);
            }
            case 21 -> {
                bind(b, a, true);
                leave("g_reverse_target_leave");
            }
            case 22 -> {
                if (!back("g_reverse_target_leave")) return false;
                run.send("g_reverse_rejoined");
            }
            case 23 -> {
                run.finish();
                check(run.endings == 4 && value(a) == 0 && value(b) == 0, "Support closeout");
                run.send("g_clean");
            }
            case 24 -> { return true; }
            default -> throw new AssertionError("Invalid support step");
        }
        stage++;
        return false;
    }
}
