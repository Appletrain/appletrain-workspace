package io.wifi.starrailexpress.game;

import com.google.gson.JsonParser;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.stats.Stats;
import net.minecraft.world.level.storage.LevelResource;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/** Change state at the last possible tick, and verify files before another player save can mask a miss. */
final class StorageProbe {
    private static final String ADVANCEMENT = "minecraft:story/mine_stone";
    private static Path directory(ServerLevel level) {
        return level.getServer().getWorldPath(LevelResource.PLAYER_DATA_DIR);
    }

    private static void tag(Path file, TestPlayer actor, String expected) throws Exception {
        var value = NbtIo.readCompressed(file, NbtAccounter.unlimitedHeap());
        if (!value.getUUID("UUID").equals(actor.getUUID()) || !value.contains("Inventory")
                || value.getList("Tags", Tag.TAG_STRING).stream().noneMatch(t -> expected.equals(t.getAsString()))) {
            throw new AssertionError("Missing saved generation " + expected);
        }
    }

    static void onTick(ServerLevel level, List<TestPlayer> players, int tick) throws Exception {
        if (tick < 6000 || tick % 6000 > 1) return;
        int version = tick / 6000;
        String marker = "autosave_" + version;
        var holder = level.getServer().getAdvancements().get(ResourceLocation.parse(ADVANCEMENT));
        if (holder == null) throw new AssertionError("Missing test advancement");
        String criterion = holder.value().criteria().keySet().iterator().next();
        for (var actor : players) {
            if (tick % 6000 == 0) {
                actor.removeTag("autosave_" + (version - 1));
                if (!actor.addTag(marker)) throw new AssertionError("Tag add failed");
                actor.awardStat(Stats.JUMP);
                var item = actor.getAdvancements().getOrStartProgress(holder).getCriterion(criterion);
                if (version % 2 == 1) item.grant(); else item.revoke();
                continue;
            }
            Path dir = directory(level);
            var id = actor.getStringUUID();
            tag(dir.resolve(id + ".dat"), actor, marker);
            if (version > 1) tag(dir.resolve(id + ".dat_old"), actor, "autosave_" + (version - 1));
            var stats = JsonParser.parseString(Files.readString(dir.resolveSibling("stats").resolve(id + ".json")));
            var adv = JsonParser.parseString(Files.readString(dir.resolveSibling("advancements").resolve(id + ".json")));
            int value = stats.getAsJsonObject().getAsJsonObject("stats").getAsJsonObject("minecraft:custom")
                    .get("minecraft:jump").getAsInt();
            if (value != version || adv.getAsJsonObject().has(ADVANCEMENT) != (version % 2 == 1))
                throw new AssertionError("Stale statistic or advancement");
        }
        if (tick % 6000 == 1) Files.writeString(Path.of("receipts.csv"),
                version + "," + players.size() + "\n", java.nio.file.StandardOpenOption.CREATE,
                java.nio.file.StandardOpenOption.APPEND);
    }

    static void checkDepartures(ServerLevel level, List<TestPlayer> players, int round, boolean rotate) throws Exception {
        for (var actor : players) {
            var dir = directory(level);
            var id = actor.getStringUUID();
            tag(dir.resolve(id + ".dat"), actor, "burst_round_" + round);
            if (!rotate && round > 1) {
                tag(dir.resolve(id + ".dat_old"), actor, "burst_round_" + (round - 1));
                if (!actor.getTags().contains("burst_round_" + (round - 1)))
                    throw new AssertionError("Previous login was not reloaded");
            }
            for (var category : List.of("stats", "advancements")) {
                var text = Files.readString(dir.resolveSibling(category).resolve(id + ".json"));
                if (!JsonParser.parseString(text).isJsonObject()) throw new AssertionError("Invalid " + category);
            }
        }
    }
}
