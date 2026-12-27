package test;

import io.wifi.starrailexpress.content.command.ListRoleInRoundCommand;
import io.wifi.starrailexpress.game.GameUtils;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

/** Compare the fixed GameTest roster without writing player names or role assignments. */
final class RosterCheck {
    private RosterCheck() {}

    static void verify(ServerLevel level) throws Exception {
        String text = ListRoleInRoundCommand.generateRoleInRoundText(level).getString();
        if (text.lines().count() != level.players().size()) throw new AssertionError("Incomplete roster");
        for (ServerPlayer player : level.players()) {
            String marker = GameUtils.isPlayerAliveAndSurvival(player) ? "[Alive] " : "[Dead] ";
            if (!text.contains(marker + player.getName().getString() + ": ")) {
                throw new AssertionError("Missing roster entry");
            }
        }
        long bytes = ThreadAllocations.measure(50, 100, () -> {
            if (!text.equals(ListRoleInRoundCommand.generateRoleInRoundText(level).getString())) {
                throw new AssertionError("Unstable roster");
            }
        });
        var sha = MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8));
        Files.writeString(Path.of("roster.json"), "{\"reads\":100,\"allocatedBytes\":" + bytes
                + ",\"sha256\":\"" + HexFormat.of().formatHex(sha) + "\"}");
    }
}
