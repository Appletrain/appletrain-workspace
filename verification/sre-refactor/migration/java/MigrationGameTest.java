package io.wifi.starrailexpress.game;

import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.SREConfig;
import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.GameType;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

/** One dedicated server per profile and composition. No references to optional classes on the removal path. */
public final class MigrationGameTest implements FabricGameTest {
    static final ResourceLocation SLOT = ResourceLocation.parse("timegap:time_slot");
    static final ResourceLocation VENDELA = ResourceLocation.parse("timegap:vendela");
    static final ResourceLocation REWIND = ResourceLocation.parse("timegap:time_slot_rewind");
    private boolean active;

    private static void catalogue(GameTestHelper helper, boolean installed) {
        var loader = FabricLoader.getInstance();
        var profile = SREConfig.instance().balanceProfile.name();
        helper.assertTrue(profile.equals(System.getProperty("trial.profile")), "Unexpected preset");
        helper.assertTrue(loader.isModLoaded("timegap") == installed, "Unexpected mod composition");
        helper.assertTrue((TMMRoles.getRole(SLOT) != null) == installed
                && (TMMRoles.getRole(VENDELA) != null) == installed, "Role registration mismatch");
        helper.assertTrue(RoleSkill.getSkillEntry(REWIND).isPresent() == installed, "Skill registration mismatch");
        int size = TMMRoles.ROLES.size();
        int expected = (profile.equals("CLASSIC") ? 258 : 260) + (installed ? 2 : 0);
        helper.assertTrue(size == expected, "Unexpected registered role count " + size);
        long items = BuiltInRegistries.ITEM.keySet().stream().filter(id -> id.getNamespace().equals("timegap")).count();
        helper.assertTrue(items == (installed ? 4 : 0), "Unexpected timegap item count " + items);
        try {
            Files.write(Path.of("loaded.txt"), loader.getAllMods().stream()
                    .map(mod -> mod.getMetadata().getId()).sorted().toList());
            Files.writeString(Path.of("catalogue.txt"), profile + " " + size + " " + items + "\n");
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private static void start(ServerLevel world, List<TestPlayer> actors) {
        var areas = AreasWorldComponent.KEY.get(world);
        areas.setRoomCount(40);
        actors.forEach(actor -> actor.setGameMode(GameType.ADVENTURE));
        GameUtils.setForcedReadyPlayers(actors.stream().map(TestPlayer::getUUID).toList());
        var mode = new SREMurderGameMode(SRE.id("migration"), 24000, 1) {
            @Override
            public void initializeGame(ServerLevel level, SREGameWorldComponent game, List<ServerPlayer> players) {
                game.clearRoleMap(false);
                game.addRole(actors.getFirst(), TMMRoles.CIVILIAN, false);
                game.addRole(actors.getLast(), TMMRoles.KILLER, false);
            }
        };
        GameUtils.trueStartGame(world, mode, 24000);
        GameUtils.initializeGame(world);
        actors.getFirst().teleportTo(1.5, -60, 1.5);
        actors.getLast().teleportTo(5.5, -60, 1.5);
        areas.setPlayArea(actors.getFirst().getBoundingBox().inflate(100, 30, 100));
    }

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 400)
    public void extensionLifecycle(GameTestHelper helper) {
        var world = helper.getLevel();
        var game = SREGameWorldComponent.KEY.get(world);
        boolean installed = Boolean.getBoolean("trial.installed");
        catalogue(helper, installed);
        var actors = List.of(new TestPlayer(world, "TrialOne"), new TestPlayer(world, "TrialTwo"));
        GameLifecycleEvents.ALLOW_GAME_END.register((level, winner, loose) -> !active);
        active = true;
        helper.runAfterDelay(3, () -> {
            start(world, actors);
            if (installed) TimegapTrial.assign(helper, actors.getFirst());
        });
        if (Boolean.getBoolean("trial.boundaries")) {
            helper.assertTrue(installed, "Boundary checks require timegap");
            helper.runAfterDelay(115, () -> {
                helper.assertTrue(game.isRunning(), "Missing first round");
                active = false;
                GameUtils.finalizeGame(world);
                helper.assertTrue(!game.isRunning(), "First round did not stop");
            });
            helper.runAfterDelay(121, () -> {
                try {
                    active = true;
                    start(world, actors);
                    helper.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE,
                            "Second round did not start");
                    TimegapTrial.checkBoundaries(helper, actors.getFirst(), actors.getLast());
                } finally {
                    active = false;
                    if (game.isRunning()) GameUtils.finalizeGame(world);
                    for (var actor : actors) actor.close();
                }
                helper.succeed();
            });
            return;
        }
        helper.runAfterDelay(115, () -> {
            try {
                helper.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE
                        && world.getServer().getPlayerList().getPlayerCount() == 2, "Round or players lost");
                Runnable after = () -> {};
                if (installed) {
                    after = TimegapTrial.exercise(helper, actors.getFirst(), actors.getLast());
                } else {
                    helper.assertTrue(game.getRole(actors.getFirst()) == TMMRoles.CIVILIAN
                            && game.getRole(actors.getLast()) == TMMRoles.KILLER, "Base roles lost after removal");
                }
                active = false;
                GameUtils.finalizeGame(world);
                helper.assertTrue(!game.isRunning(), "Round not closed");
                after.run();
            } finally {
                active = false;
                if (game.isRunning()) GameUtils.finalizeGame(world);
                for (var actor : actors) actor.close();
            }
            helper.succeed();
        });
    }
}
