package io.wifi.starrailexpress.game;

import com.cheese.rolepack.role.GigantismProbe;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.SREConfig;
import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.role.RoleRuntime;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.SREAbilityPlayerComponent;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.contract.economy.EconomyEvents.LedgerCategory;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.contract.match.PlayerParticipation;
import io.wifi.starrailexpress.contract.match.RoundTime;
import com.habitrain.lottery.api.bridge.LotteryOperations;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.network.protocol.common.ClientboundCustomPayloadPacket;
import net.minecraft.world.level.GameType;
import org.agmas.harpymodloader.component.WorldModifierComponent;
import org.agmas.harpymodloader.modifiers.HMLModifiers;
import org.ladysnake.cca.internal.base.ComponentUpdatePayload;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.TreeMap;

/** Server-side registration, blocked skills and synthetic connections. No external clients. */
public final class WorkspaceGameTest implements FabricGameTest {
    private static final int[] SIZES = {2, 4, 8, 12, 20, 40};
    private static boolean active;

    private static long modifierPackets(TestPlayer player) {
        player.channel.runPendingTasks();
        player.channel.flushOutbound();
        return player.channel.outboundMessages().stream().filter(packet ->
                packet instanceof ClientboundCustomPayloadPacket custom
                        && custom.payload() instanceof ComponentUpdatePayload<?> update
                        && update.componentKeyId().equals(WorldModifierComponent.KEY.getId())).count();
    }

    private static void verifyModifierSync(GameTestHelper helper, TestPlayer player) {
        var world = WorldModifierComponent.getInstance(player.level());
        var giant = HMLModifiers.getModifier(net.minecraft.resources.ResourceLocation.parse("western_cowboy:gigantism"));
        var uuid = player.getUUID();
        var provider = SRE.id("probe");
        var grant = java.util.UUID.randomUUID();
        long before = modifierPackets(player);
        world.addModifier(uuid, giant);
        world.claimModifier(uuid, giant, provider, grant);
        world.claimModifier(uuid, giant, provider, grant);
        world.removeModifier(uuid, giant);
        helper.assertTrue(world.isModifier(player, giant) && modifierPackets(player) == before + 1,
                "Duplicate or missing effective grant sync");
        world.releaseModifier(uuid, giant, provider, grant);
        world.releaseModifier(uuid, giant, provider, grant);
        helper.assertTrue(!world.isModifier(player, giant) && modifierPackets(player) == before + 2,
                "Duplicate or missing final release sync");
        SRE.LOGGER.info("[acceptance] T17 both release orders, repeated claims and exactly two syncs passed");
    }

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 1200)
    public void rosterAndLoad(GameTestHelper helper) {
        var world = helper.getLevel();
        var game = SREGameWorldComponent.KEY.get(world);
        var profile = SREConfig.instance().balanceProfile;
        helper.assertTrue(profile.name().equals(System.getProperty("closeout.profile")), "Wrong profile " + profile);
        boolean production = profile == SREConfig.BalanceProfile.PRODUCTION_V5;
        helper.assertTrue((ProductionBalance.preset() != null) == production, "Unexpected production preset");
        var actors = new ArrayList<TestPlayer>();
        var rounds = new RoundProbe(helper);
        var mode = new SREMurderGameMode(SRE.id("acceptance"), 6000, 1);
        boolean available = game.isSkillAvailable;
        GameLifecycleEvents.ALLOW_GAME_END.register((level, winner, loose) -> !active);
        active = true;
        class Batch {
            private int attempts;
            private Runnable verifyReceipt;

            void finish() {
                active = false;
                game.isSkillAvailable = available;
                if (game.isRunning()) GameUtils.finalizeGame(world);
                for (var player : actors) {
                    game.removeRole(player);
                    player.close();
                }
                actors.clear();
            }

            void populate(int n) {
                while (actors.size() < n) {
                    var actor = new TestPlayer(world, "Probe" + actors.size());
                    actors.add(actor);
                    actor.setGameMode(GameType.ADVENTURE);
                    game.addRole(actor, actors.size() % 4 == 1 ? TMMRoles.KILLER : TMMRoles.CIVILIAN, false);
                }
            }

            void verifyRoles() {
                var actor = actors.getFirst();
                helper.assertTrue(RoleRuntime.server() == world.getServer(), "Stale server in role API");
                helper.assertTrue(RoleRuntime.replay() == SRE.REPLAY_MANAGER, "Stale replay in role API");
                helper.assertTrue(RoundTime.ticks(1, 15) == 1500, "Incorrect round duration");
                var operations = LotteryOperations.current();
                var playerId = actor.getUUID();
                helper.assertTrue(operations.setCopies(playerId, "gun", "closeout", 2), "Cannot persist copies");
                helper.assertTrue(operations.adjustCopies(playerId, "revolver", "closeout", -1)
                        && operations.skinCopies(playerId, "gun", "closeout") == 1, "Skin copy alias mismatch");
                helper.assertTrue(operations.setCopies(playerId, "gun", "closeout", 0), "Cannot clear copies");
                int remaining = operations.remainingUses(actor);
                helper.assertTrue(LotteryOperations.inventory().readInventory(playerId).orElseThrow()
                        .equals(operations.inventory(playerId)), "Inventory view differs from legacy service");
                helper.assertTrue(remaining > 0 && LotteryOperations.quota().deductUses(actor, Integer.MAX_VALUE) == remaining
                        && operations.remainingUses(actor) == 0 && operations.deductUses(actor, 1) == 0,
                        "Daily card deduction exceeded the account quota");
                SRE.LOGGER.info("[acceptance] T28 old and new inventory and quota views passed");
                var wallet = SREPlayerShopComponent.KEY.get(actor);
                var ability = SREAbilityPlayerComponent.KEY.get(actor);
                var roles = new TreeMap<>(TMMRoles.ROLES);
                helper.assertTrue(roles.size() >= (production ? 260 : 258), "Incomplete roster " + roles.size());
                int checks = 0;
                for (var entry : roles.entrySet()) {
                    var role = entry.getValue();
                    String id = entry.getKey().toString();
                    helper.assertTrue(role.isInCatalog(), "Legacy registration " + id);
                    game.addRole(actor, role, false);
                    helper.assertTrue(game.getRole(actor) == role, "Assignment failed " + id);
                    ability.init(false);
                    var definitions = RoleSkill.getSelectableDefinitions(role);
                    int before = wallet.balance;
                    for (int slot = 0; slot < Math.max(1, definitions.size()); slot++) {
                        boolean cast = RoleSkill.beginUse(actor, actors.get(1).getUUID(), slot, RoleSkill.Phase.PRESS, false);
                        helper.assertTrue(!cast && wallet.balance == before, "Blocked action changed state " + id);
                        checks++;
                    }
                    var shop = ShopContent.getShopEntries(role.getIdentifier());
                    if (id.equals("western_cowboy:killer_duelist") || id.equals("western_cowboy:neutral_duelist")) {
                        helper.assertTrue(shop != null && shop.isEmpty(), "Unexpected duelist shop " + id);
                    }
                    SRE.LOGGER.info("[acceptance] role={} selectable={} shop={} kit={}", id,
                            definitions.size(), shop == null ? 0 : shop.size(), role.getDefaultItems().size());
                    game.removeRole(actor);
                    helper.assertTrue(game.getRole(actor) != role, "Removal failed " + id);
                }
                game.addRole(actor, TMMRoles.KILLER, false);
                wallet.initializeBalance(100);
                wallet.award(-7, LedgerCategory.ROLE_SKILL_COST);
                helper.assertTrue(wallet.balance == 93, "Unexpected balance after debit " + wallet.balance);
                wallet.replaceBalance(68, LedgerCategory.ADMIN_OR_REFUND);
                helper.assertTrue(wallet.balance == 68, "Unexpected replacement balance " + wallet.balance);
                SRE.LOGGER.info("[acceptance] profile={} roles={} blocked_checks={}", profile, roles.size(), checks);
            }

            void sample(int group, int tick, long[] times) {
                try {
                    if (tick == -3) populate(SIZES[group]);
                    if (tick < 0) {
                        helper.runAfterDelay(1, () -> sample(group, tick + 1, times));
                        return;
                    }
                    if (tick == 0) {
                        for (var actor : actors) actor.setGameMode(GameType.ADVENTURE);
                        if (group == 0 && verifyReceipt == null) {
                            if (!NpcProbe.disconnect(helper)) {
                                helper.assertTrue(++attempts < 300, "Initial website handshake timeout");
                                helper.runAfterDelay(1, () -> sample(group, tick, times));
                                return;
                            }
                            NpcProbe.verify(helper, actors.getFirst(), actors.get(1));
                            verifyReceipt = com.kghua.npcai.mailbridge.MailRetryProbe.verify(helper, actors.getFirst());
                        }
                        if (group == 0 && Boolean.getBoolean("closeout.loopback")) {
                            if (!com.kghua.npcai.webbridge.WebBridge.isReady()) {
                                helper.assertTrue(++attempts < 600, "Website reconnect timeout");
                                helper.runAfterDelay(1, () -> sample(group, tick, times));
                                return;
                            }
                            verifyReceipt.run();
                            SRE.LOGGER.info("[acceptance] T29 legacy config and loopback reconnect without duplicate mail passed");
                        }
                        var areas = AreasWorldComponent.KEY.get(world);
                        areas.setRoomCount(40);
                        if (group < 2) rounds.prepare();
                        GameUtils.setForcedReadyPlayers(actors.stream().map(TestPlayer::getUUID).toList());
                        GameUtils.trueStartGame(world, mode, 6000);
                        helper.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.STARTING,
                                "Start confirmation rejected for group " + group);
                        GameUtils.initializeGame(world);
                        helper.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE,
                                "Round initialization failed for group " + group);
                        areas.setPlayArea(actors.getFirst().getBoundingBox().inflate(100, 30, 100));
                        if (group == 0) {
                            game.isSkillAvailable = false;
                            verifyRoles();
                            GunDropProbe.verify(helper, actors.getFirst(), actors.get(1), production);
                            StepOneProbe.verify(helper, actors.getFirst(), actors.get(1));
                            com.cheese.rolepack.role.OtakuProbe.verify(helper, actors.getFirst(), true);
                            GigantismProbe.verify(helper, actors.getFirst(), actors.get(1));
                            verifyModifierSync(helper, actors.getFirst());
                        }
                        game.isSkillAvailable = true;
                        for (int i = 0; i < actors.size(); i++) {
                            game.addRole(actors.get(i), i % 4 == 0 ? TMMRoles.KILLER : TMMRoles.CIVILIAN, false);
                        }
                    }
                    if (tick == 1 && group < 2) rounds.running(actors.getFirst());
                    if (tick == 2 && group < 2) rounds.checkAsync();
                    if (tick == 3 && group == 1) RestrictionProbe.verify(helper, actors);
                    if (tick == 6 && group < 2) SuikaProbe.verify(helper, actors, group);
                    helper.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE,
                            "Round stopped at " + SIZES[group] + " tick " + tick);
                    helper.assertTrue(world.getServer().getPlayerList().getPlayerCount() == SIZES[group],
                            "Lost test player");
                    for (var actor : actors) {
                        helper.assertTrue(GameUtils.isPlayerAliveAndSurvival(actor), "Spectator at " + tick);
                        helper.assertTrue(PlayerParticipation.isActive(actor), "Public participation rule at " + tick);
                        actor.channel.runPendingTasks();
                        Object message;
                        while ((message = actor.channel.readOutbound()) != null) {
                            io.netty.util.ReferenceCountUtil.release(message);
                        }
                    }
                    if (tick >= 10) {
                        long[] ticks = world.getServer().getTickTimesNanos();
                        times[tick - 10] = ticks[Math.floorMod(world.getServer().getTickCount() - 1, ticks.length)];
                    }
                    if (tick < 109) {
                        helper.runAfterDelay(1, () -> sample(group, tick + 1, times));
                        return;
                    }
                    Arrays.sort(times);
                    helper.assertTrue(times[0] > 0, "Missing tick sample");
                    SRE.LOGGER.info("[acceptance] synthetic={} n={} p50_us={} p95_us={} max_us={}",
                            SIZES[group], times.length, times[49] / 1000, times[94] / 1000, times[99] / 1000);
                    GameUtils.finalizeGame(world);
                    if (group < 2) SuikaProbe.settled(helper, actors.getFirst(), group);
                    if (group < 2) rounds.afterSettlement();
                    helper.assertTrue(!game.isRunning(), "Round failed to settle");
                    if (group + 1 < SIZES.length) {
                        helper.runAfterDelay(1, () -> sample(group + 1, -3, times));
                        return;
                    }
                } catch (RuntimeException | Error error) {
                    finish();
                    throw error;
                }
                finish();
                GunDropProbe.fire(helper, false, () -> GunDropProbe.fire(helper, true, helper::succeed));
            }
        }
        RegistryReloadProbe.verify(helper);
        new Batch().sample(0, -3, new long[100]);
    }
}
