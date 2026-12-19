import com.habitrain.lottery.record.LocalMatchRecordStore;
import net.exmo.sre.record.MatchRecord;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.util.Locale;

/** Rehearse startup repair on synthetic records. Never open a supplied world. */
public final class RecordRepair {
    private static final FileTime MARK = FileTime.fromMillis(1_600_000_000_000L);
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory(Path.of(".").toAbsolutePath().normalize(), "records-");
        Path matches = Files.createDirectories(root.resolve("records/matches"));
        Path index = root.resolve("records/index.jsonl");
        StringBuilder rows = new StringBuilder("scenario,trial,repair_ms,rewritten\n");
        for (int count : new int[]{0, 200}) {
            for (int i = 0; i < count; i++) {
                var record = new MatchRecord();
                record.matchId = "round_" + i;
                record.createdAt = i + 1;
                record.playerCount = 40;
                record.winningTeam = "civilian";
                for (int n = 0; n < record.playerCount; n++) {
                    var player = new MatchRecord.MatchPlayer();
                    player.name = "Player" + n;
                    player.roleId = n % 4 == 0 ? "killer" : "civilian";
                    record.players.add(player);
                }
                for (int n = 0; n < 100; n++) {
                    var event = new MatchRecord.MatchEvent();
                    event.type = "task";
                    event.relativeTimestamp = n * 1000;
                    event.actorName = record.players.get(n % 40).name;
                    event.textJson = "{\"text\":\"completed\"}";
                    record.events.add(event);
                }
                Files.writeString(matches.resolve(record.matchId + ".json"), record.toJson());
            }
            if (!LocalMatchRecordStore.repairIndex(root)) throw new AssertionError("initial repair");
            String expected = Files.readString(index);
            if (expected.lines().count() != count) throw new AssertionError("record count");
            for (boolean torn : new boolean[]{false, true}) {
                if (torn && count == 0) continue;
                for (int trial = -3; trial < 15; trial++) {
                    if (torn) Files.writeString(index, expected.substring(0, expected.length() - 7));
                    Files.setLastModifiedTime(index, MARK);
                    long start = System.nanoTime();
                    if (!LocalMatchRecordStore.repairIndex(root)) throw new AssertionError("repair failed");
                    long nanos = System.nanoTime() - start;
                    boolean rewritten = !MARK.equals(Files.getLastModifiedTime(index));
                    if (!Files.readString(index).equals(expected) || (torn && !rewritten)) throw new AssertionError("stale index");
                    if (trial >= 0) rows.append(String.format(Locale.ROOT, "%s,%d,%.4f,%s%n",
                            torn ? "truncated" : count == 0 ? "empty" : "intact", trial, nanos / 1e6, rewritten));
                }
            }
        }
        Files.writeString(Path.of("repairs.csv"), rows);
    }
}
