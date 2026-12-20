package test.challenge;

import com.google.gson.JsonParser;
import com.habitrain.core.api.role.v3.RoleKey;
import com.habitrain.core.api.role.v3.action.RoleActionClientApi;
import com.habitrain.core.api.role.v3.state.StateScope;
import com.habitrain.core.client.role.RoleStateClientCache;
import net.minecraft.client.Minecraft;
import net.minecraft.resources.ResourceLocation;

import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import static test.challenge.ChallengeClient.*;

/** Assertions over the actual delivered chat keys, client state and acknowledged role action. */
final class SupportMessages {
    static final RoleKey ROLE = RoleKey.of("probe_b", "watch");
    static final ResourceLocation PROGRESS = ResourceLocation.parse("probe_b:progress");
    private static final String PREFIX = "message.probe_b.";
    private final List<String> messages = new ArrayList<>();
    private int successes;

    void accept(String key) {
        if (!key.startsWith(PREFIX)) return;
        var event = key.substring(PREFIX.length());
        note("feedback=" + event);
        messages.add(event);
    }

    static Integer state(UUID id) {
        var payload = RoleStateClientCache.forSlot(PROGRESS, ROLE, StateScope.PLAYER, null, id);
        return payload == null ? null
                : JsonParser.parseString(new String(payload.encoded(), StandardCharsets.UTF_8)).getAsInt();
    }

    void verify(Minecraft client, boolean first, String step, UUID id) {
        Integer value = state(id);
        int actual = value == null ? 0 : value;
        boolean owner = step.startsWith("g_") ? first != step.startsWith("g_reverse_") : !first;
        if (!owner) check(value == null, "Unauthorized support mirror on " + step);
        note("support=" + step + " value=" + value + " received=" + messages.size());
        String side = owner ? "owner" : "target";
        switch (step) {
            case "g_initial", "clean" -> check(value == null && messages.isEmpty(), "Initial support state");
            case "g_cast", "mixed_cast" -> {
                if (owner) {
                    var other = client.getConnection().getPlayerInfo(first ? "SreSecond" : "SreFirst");
                    check(other != null, "Missing support target");
                    var target = other.getProfile().getId();
                    var data = ByteBuffer.allocate(16).putLong(target.getMostSignificantBits())
                            .putLong(target.getLeastSignificantBits()).array();
                    RoleActionClientApi.instance().send(ResourceLocation.parse("probe_b:mark"), data, (key, result) -> {
                        note("result=" + key + " ok=" + result.ok() + " reason=" + result.reasonKey());
                        check(result.ok(), "Initial support action rejected " + result.reasonKey());
                        successes++;
                    });
                }
            }
            case "g_bound", "g_cancelled" -> {
                check(!owner || actual == 1 && successes == 1, "Bind was not acknowledged");
                check(messages.equals(List.of("bound." + side)), "Wrong bind feedback " + messages);
            }
            case "g_spent", "marked", "refreshed" -> {
                check(!owner || actual == 2 && successes == 1, "Support state after hit");
                check(messages.equals(List.of("bound." + side, "triggered." + side)), "Hit feedback " + messages);
            }
            case "g_timed", "g_expired" -> {
                check(!owner || actual == (step.equals("g_timed") ? 1 : 0), "Expiry mismatch");
                check(messages.equals(List.of("bound." + side, "triggered." + side, "bound." + side)),
                        "Unexpected expiry notification");
                if (step.equals("g_expired")) messages.clear();
            }
            case "g_other_hit" -> {
                check(!owner || actual == 2, "Third participant hit");
                check(messages.equals(owner ? List.of("bound.owner", "triggered.owner") : List.of()),
                        "Wrong audience " + messages);
            }
            case "g_target_changed", "g_owner_changed", "g_target_dead", "g_owner_dead",
                    "g_rejoined", "g_reverse_rejoined" -> check(actual == 0, "Stale support " + step);
            case "g_owner_leave", "g_reverse_target_leave" -> check(!owner || actual == 1, "Not armed on disconnect");
            case "g_clean", "won", "cast", "swap_clean" -> check(value == null, "Support state not cleared " + step);
        }
    }
}
