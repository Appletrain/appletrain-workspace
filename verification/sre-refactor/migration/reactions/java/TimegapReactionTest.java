package io.wifi.starrailexpress.game;

import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.SREConfig;
import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.cca.SREAbilityPlayerComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.Item;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.Vec3;
import org.agmas.noellesroles.init.ModEffects;
import org.agmas.noellesroles.utils.RoleUtils;
import org.agmas.timegap.cca.TimeGapComponents;
import org.agmas.timegap.cca.TimeSlotComponent;
import org.agmas.timegap.init.ModItems;
import org.agmas.timegap.logic.VendelaProjectionHandler;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

/** Exercise the actual elimination pipeline. Never call the timegap damage listeners directly. */
public final class TimegapReactionTest implements FabricGameTest {
    private static final ResourceLocation SLOT = ResourceLocation.parse("timegap:time_slot");
    private static final ResourceLocation REWIND = ResourceLocation.parse("timegap:time_slot_rewind");
    private static final ResourceLocation VENDELA = ResourceLocation.parse("timegap:vendela");
    private final List<String> observations = new ArrayList<>();
    private boolean active;
    private int graceStart;

    private void record(String key, boolean value) {
        observations.add(key + "=" + value);
        try {
            Files.write(Path.of("checks.txt"), observations);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    private void start(ServerLevel level, List<TestPlayer> actors) {
        active = true;
        var areas = AreasWorldComponent.KEY.get(level);
        areas.setRoomCount(40);
        actors.forEach(p -> p.setGameMode(GameType.ADVENTURE));
        GameUtils.setForcedReadyPlayers(actors.stream().map(TestPlayer::getUUID).toList());
        var mode = new SREMurderGameMode(SRE.id("reaction_trial"), 24000, 1) {
            @Override public void initializeGame(ServerLevel world, SREGameWorldComponent game,
                                                 List<ServerPlayer> players) {
                game.clearRoleMap(false);
                for (int i = 0; i < actors.size(); i++) {
                    game.addRole(actors.get(i), i < 2 || i == 11 ? TMMRoles.KILLER : TMMRoles.CIVILIAN, false);
                }
            }
        };
        GameUtils.trueStartGame(level, mode, 24000);
        GameUtils.initializeGame(level);
        for (int i = 0; i < actors.size(); i++) {
            actors.get(i).teleportTo(1.5 + 2 * i, -60, 1.5);
        }
        areas.setPlayArea(actors.getFirst().getBoundingBox().inflate(100, 30, 100));
    }

    private static void allow(ServerPlayer p) {
        p.removeEffect(ModEffects.SAFE_TIME);
        p.removeEffect(ModEffects.SKILL_BANED);
        p.removeEffect(ModEffects.SKILL_FREEZED);
    }

    private static int offer(Item icon) {
        var entries = ShopContent.getShopEntries(VENDELA);
        return IntStream.range(0, entries.size()).filter(i -> entries.get(i).stack().is(icon)).findFirst().orElseThrow();
    }

    private void projection(GameTestHelper helper, TestPlayer buyer, TestPlayer target) {
        buyer.teleportTo(45.5, -60, 1.5);
        target.teleportTo(48.5, -60, 1.5);
        RoleUtils.changeRole(buyer, TMMRoles.getRole(VENDELA), false, false);
        allow(buyer);
        var shop = SREPlayerShopComponent.KEY.get(buyer);
        shop.initializeBalance(1200);
        int before = shop.getTotalCost();
        shop.tryBuy(offer(ModItems.ANCHOR));
        var record = TimeGapComponents.getRecord(buyer);
        helper.assertTrue(shop.balance == 1100 && record.getSnapshots().size() == 2
                && record.getSnapshots().stream().anyMatch(s -> s.uuid().equals(target.getUUID())),
                "Expected one eligible target and the creator");
        int created = VendelaProjectionHandler.start(buyer, record.getSnapshots());
        var session = VendelaProjectionHandler.get(buyer.getUUID());
        helper.assertTrue(created == 1 && session != null && session.projections.size() == 1 && !session.settled,
                "Expected one live session");
        var original = session.projections.getFirst();
        int repeat = VendelaProjectionHandler.start(buyer, record.getSnapshots());
        record("priorSessionIntact", repeat == 0 && session == VendelaProjectionHandler.get(buyer.getUUID())
                && !session.settled && session.projections.size() == 1
                && session.projections.getFirst() == original && !original.isRemoved());
        VendelaProjectionHandler.clearOnly(buyer.getUUID());
        target.close();
        helper.assertTrue(buyer.serverLevel().getServer().getPlayerList().getPlayer(target.getUUID()) == null,
                "Target still online");
        buyer.teleportTo(42.5, -60, 1.5);
        var position = buyer.position();
        helper.assertTrue(record.getSnapshots().size() == 2 && !record.isHourglassUsed()
                && record.getSnapshots().stream().anyMatch(s -> s.uuid().equals(target.getUUID()))
                && record.getSnapshots().stream().anyMatch(s -> s.uuid().equals(buyer.getUUID())
                        && position.distanceTo(new Vec3(s.x(), s.y(), s.z())) > 2.9)
                && VendelaProjectionHandler.get(buyer.getUUID()) == null && shop.balance == 1100
                && SREGameWorldComponent.KEY.get(buyer.level()).getRole(buyer) == TMMRoles.getRole(VENDELA)
                && GameUtils.isPlayerAliveAndSurvival(buyer), "Changed anchor or buyer before offline purchase");
        shop.tryBuy(offer(ModItems.HOURGLASS));
        record("offlineNoMove", position.distanceTo(buyer.position()) < 0.001);
        record("offlineNoSession", VendelaProjectionHandler.get(buyer.getUUID()) == null);
        record("offlineNoCharge", !record.isHourglassUsed() && shop.balance == 1100 && shop.getTotalCost() == before + 100);
    }

    private static Vec3 move(GameTestHelper helper, TestPlayer actor) {
        var snapshot = TimeGapComponents.getTimeSlot(actor).getSnapshot5s();
        helper.assertTrue(snapshot != null, "Missing recorded position");
        actor.teleportTo(snapshot.x() + 3, snapshot.y(), snapshot.z());
        var previous = new Vec3(snapshot.x(), snapshot.y(), snapshot.z());
        helper.assertTrue(previous.distanceTo(actor.position()) > 2.9, "No displacement before rewind");
        return previous;
    }

    private void history(GameTestHelper helper, ServerLevel level) {
        // Keep individual samples within the same tick to control the wrap point exactly.
        try (var player = new TestPlayer(level, "RingActor")) {
            var history = new TimeSlotComponent(player);
            for (int i = 1; i <= 101; i++) {
                player.setPos(1 + i / 16.0, -60, 1.5);
                history.serverTick();
                if (i >= 99) {
                    var saved = history.getSnapshot5s();
                    int oldest = i == 101 ? 2 : 1;
                    record("sample" + i, saved != null && saved.dim().equals(level.dimension())
                            && saved.x() == 1 + oldest / 16.0);
                }
            }
            var sameWorld = history.getSnapshot5s();
            helper.assertTrue(sameWorld != null && history.rewind() && player.getX() == sameWorld.x(),
                    "Same-dimension control failed");
            var other = level.getServer().getLevel(Level.NETHER);
            helper.assertTrue(other != null && other != level, "Expected a second dimension");
            player.teleportTo(other, 0.5, 84, 0.5, 0, 0);
            helper.assertTrue(player.serverLevel() == other && sameWorld.equals(history.getSnapshot5s()),
                    "Dimension transfer or retained snapshot failed");
            var before = player.position();
            record("crossDimensionDenied", !history.rewind() && player.serverLevel() == other
                    && player.position().equals(before));
            history.clear();
            record("clearHidesHistory", history.getSnapshot5s() == null);
        }
    }

    private void passive(GameTestHelper helper, TestPlayer victim, TestPlayer killer) {
        var saved = move(helper, victim);
        var ability = SREAbilityPlayerComponent.KEY.get(victim);
        helper.assertTrue(ability.canUseSkill(REWIND), "Passive rewind unavailable");
        GameUtils.killPlayer(victim, false, killer, GameConstants.DeathReasons.GENERIC);
        helper.assertTrue(GameUtils.isPlayerAliveAndSurvival(victim) && victim.position().distanceTo(saved) < 0.001
                && ability.getSkillState(REWIND).cooldown == 3000, "Lethal rewind was not exercised");
        helper.assertTrue(!RoleSkill.beginUse(victim), "Active bypassed passive cooldown");
    }

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 450)
    public void lethalWindow(GameTestHelper helper) {
        var level = helper.getLevel();
        var game = SREGameWorldComponent.KEY.get(level);
        helper.assertTrue(SREConfig.instance().balanceProfile.name().equals(System.getProperty("trial.profile")),
                "Wrong profile");
        try {
            Files.write(Path.of("loaded.txt"), FabricLoader.getInstance().getAllMods().stream()
                    .map(mod -> mod.getMetadata().getId()).sorted().toList());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        var actors = IntStream.range(0, 14).mapToObj(i -> new TestPlayer(level, "React" + i)).toList();
        var gone = actors.get(0);
        var live = actors.get(1);
        var saved = actors.get(2);
        var lost = actors.get(3);
        var unsourced = actors.get(4);
        var twice = actors.get(5);
        var spent = actors.get(6);
        var late = actors.get(7);
        var disconnectedSourceVictim = actors.get(10);
        var leaving = actors.get(11);
        var caster = actors.get(12);
        var control = actors.get(13);
        var nextRound = new ArrayList<>(actors.subList(0, 9));
        nextRound.add(caster);
        nextRound.add(control);
        GameLifecycleEvents.ALLOW_GAME_END.register((world, winner, loose) -> !active);
        helper.runAfterDelay(3, () -> {
            history(helper, level);
            start(level, actors);
            for (var actor : actors.subList(2, 8)) RoleUtils.changeRole(actor, TMMRoles.getRole(SLOT), false, false);
            RoleUtils.changeRole(disconnectedSourceVictim, TMMRoles.getRole(SLOT), false, false);
        });
        helper.runAfterDelay(115, () -> {
            helper.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE, "Missing first round");
            game.getModeRuntime().safeTimeStarted = 0;
            game.isSkillAvailable = true;
            actors.forEach(TimegapReactionTest::allow);
            graceStart = level.getServer().getTickCount();
            passive(helper, saved, gone);
            passive(helper, lost, live);
            passive(helper, unsourced, null);
            passive(helper, twice, live);
            passive(helper, disconnectedSourceVictim, leaving);
            record("fivePassiveRewinds", true);
            var old = move(helper, spent);
            var skill = SREAbilityPlayerComponent.KEY.get(spent);
            int count = skill.getCastCount(REWIND);
            helper.assertTrue(RoleSkill.beginUse(spent) && spent.position().distanceTo(old) < 0.001
                    && skill.getCastCount(REWIND) == count + 1 && skill.getSkillState(REWIND).cooldown == 3000,
                    "Active rewind was not exercised");
            GameUtils.killPlayer(spent, false, live, GameConstants.DeathReasons.GENERIC);
            record("activeThenLethal", !GameUtils.isPlayerAliveAndSurvival(spent));
            GameUtils.killPlayer(twice, false, live, GameConstants.DeathReasons.GENERIC);
            record("secondLethal", !GameUtils.isPlayerAliveAndSurvival(twice));
            GameUtils.forceKillPlayer(gone, false, saved, GameConstants.DeathReasons.GENERIC);
            helper.assertTrue(!GameUtils.isPlayerAliveAndSurvival(gone) && GameUtils.isPlayerAliveAndSurvival(live),
                    "Killer control mismatch");
            leaving.close();
            helper.assertTrue(level.getServer().getPlayerList().getPlayer(leaving.getUUID()) == null,
                    "Source still online");
            projection(helper, actors.get(8), actors.get(9));
        });
        // GameTest callbacks run before END_SERVER_TICK, where timegap evaluates expiry.
        helper.runAfterDelay(215, () -> record("aliveBeforeExpiry",
                level.getServer().getTickCount() == graceStart + 100
                && List.of(saved, lost, unsourced, disconnectedSourceVictim).stream()
                        .allMatch(GameUtils::isPlayerAliveAndSurvival)));
        helper.runAfterDelay(216, () -> record("resolvedAfterExpiry",
                level.getServer().getTickCount() == graceStart + 101
                && !GameUtils.isPlayerAliveAndSurvival(lost) && !GameUtils.isPlayerAliveAndSurvival(unsourced)));
        helper.runAfterDelay(218, () -> {
            helper.assertTrue(game.isRunning() && GameUtils.isPlayerAliveAndSurvival(live), "Lost live source");
            record("sourceEliminated", GameUtils.isPlayerAliveAndSurvival(saved));
            record("sourceDisconnected", GameUtils.isPlayerAliveAndSurvival(disconnectedSourceVictim));
            record("sourceAlive", !GameUtils.isPlayerAliveAndSurvival(lost));
            record("sourceMissing", !GameUtils.isPlayerAliveAndSurvival(unsourced));
            allow(late);
            passive(helper, late, null);
            active = false;
            GameUtils.finalizeGame(level);
            helper.assertTrue(!game.isRunning(), "First round not finalized");
            disconnectedSourceVictim.close();
        });
        helper.runAfterDelay(224, () -> {
            start(level, nextRound);
            game.getModeRuntime().safeTimeStarted = 0;
            game.isSkillAvailable = true;
            var fresh = actors.get(8);
            nextRound.forEach(TimegapReactionTest::allow);
            helper.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE
                    && GameUtils.isPlayerAliveAndSurvival(live) && !live.hasEffect(ModEffects.SAFE_TIME)
                    && !game.getModeRuntime().isInOpeningSafeTime(level), "Missing unprotected second round");
            for (var actor : List.of(late, caster, fresh)) {
                RoleUtils.changeRole(actor, TMMRoles.getRole(SLOT), false, false);
                allow(actor);
                helper.assertTrue(game.getRole(actor) == TMMRoles.getRole(SLOT)
                        && GameUtils.isPlayerAliveAndSurvival(actor)
                        && SREAbilityPlayerComponent.KEY.get(actor).canUseSkill(REWIND), "Inactive rewind control");
            }
            // Keep the player with a prior grace window separate from both new-round attempts.
            record("historyEmpty", List.of(late, caster, fresh).stream()
                    .allMatch(actor -> TimeGapComponents.getTimeSlot(actor).getSnapshot5s() == null));
            helper.assertTrue(game.getRole(control) == TMMRoles.CIVILIAN && GameUtils.isPlayerAliveAndSurvival(control),
                    "Unusable civilian control");
            GameUtils.killPlayer(control, false, live, GameConstants.DeathReasons.GENERIC);
            helper.assertTrue(!GameUtils.isPlayerAliveAndSurvival(control), "Opening protection blocked control");
            record("ordinaryDeathControl", true);
            var ability = SREAbilityPlayerComponent.KEY.get(caster);
            int count = ability.getCastCount(REWIND);
            int cooldown = ability.getSkillState(REWIND).cooldown;
            var previous = caster.position();
            boolean cast = RoleSkill.beginUse(caster);
            record("noSkillOnEmptyHistory", cooldown == 0 && !cast && ability.getCastCount(REWIND) == count
                    && ability.getSkillState(REWIND).cooldown == cooldown && caster.position().equals(previous));
            caster.teleportTo(previous.x, previous.y, previous.z);
            var freshStart = fresh.position();
            GameUtils.killPlayer(fresh, false, live, GameConstants.DeathReasons.GENERIC);
            record("noPassiveOnEmptyHistory", !GameUtils.isPlayerAliveAndSurvival(fresh));
            if (GameUtils.isPlayerAliveAndSurvival(fresh)) {
                fresh.teleportTo(freshStart.x, freshStart.y, freshStart.z);
            }
        });
        helper.runAfterDelay(330, () -> {
            record("priorGraceCleared", game.isRunning() && GameUtils.isPlayerAliveAndSurvival(late));
            active = false;
            GameUtils.finalizeGame(level);
            for (var player : nextRound) player.close();
            helper.assertTrue(observations.stream().allMatch(x -> x.endsWith("=true")), "See failed checks.txt flags");
            helper.succeed();
        });
    }
}
