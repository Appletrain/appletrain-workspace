package io.wifi.starrailexpress.game;

import com.habitrain.core.game.sre.role.HabiRoleItems;
import com.habitrain.core.game.sre.role.HabiRoles;
import com.habitrain.core.game.sre.role.NecromancerReviveSupport;
import com.habitrain.core.game.sre.role.SreRolePoolFilter;
import com.habitrain.core.game.sre.role.component.FlowerGirlComponent;
import com.habitrain.core.game.sre.role.drone.DronePayloadCategory;
import com.habitrain.core.game.sre.role.drone.DronePayloadHandler;
import com.habitrain.core.game.sre.role.sins.SinAssignmentProbe;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.NormalRole;
import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.SRERole;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.api.role.RoleItemActions;
import io.wifi.starrailexpress.cca.SREArmorPlayerComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.contract.combat.ThrownItem;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.GameType;
import pro.fazeclan.river.stupid_express.constants.SERoles;
import pro.fazeclan.river.stupid_express.role.necromancer.cca.NecromancerComponent;
import java.util.HashSet;

/** Real inventory, pack callbacks, native components and player targeting in an isolated level. */
final class RoleContentProbe {
    static void verify(GameTestHelper helper) {
        var level = helper.getLevel();
        var game = SREGameWorldComponent.KEY.get(level);
        var previous = game.getGameStatus();
        var credits = NecromancerComponent.KEY.get(level);
        int start = credits.getAvailableRevives();
        try (var giver = new TestPlayer(level, "flower_actor"); var target = new TestPlayer(level, "flower_viewer")) {
            giver.setGameMode(GameType.ADVENTURE);
            target.setGameMode(GameType.ADVENTURE);
            giver.moveTo(0.5, 220, 0.5, 0, 0);
            target.moveTo(0.5, 220, 3.5, 0, 0);
            game.setGameStatus(SREGameWorldComponent.GameStatus.ACTIVE);
            game.addRole(giver, HabiRoles.FLOWER_GIRL, false);
            game.addRole(target, TMMRoles.CIVILIAN, false);
            giver.getInventory().clearContent();
            target.getInventory().clearContent();
            var shop = SREPlayerShopComponent.KEY.get(giver);
            var offers = ShopContent.getShopEntries(HabiRoles.FLOWER_GIRL_ID);
            var bouquet = offers.getFirst();
            shop.balance = 199;
            helper.assertTrue(offers.size() == 2 && bouquet.price() == 200 && offers.getLast().price() == 150
                    && !bouquet.hasEnoughCurrency(giver), "Unexpected flower shop prices or currency");
            shop.balance = 400;
            helper.assertTrue(bouquet.hasEnoughCurrency(giver) && bouquet.canBuy(giver) && bouquet.onBuy(giver),
                    "Bouquet purchase failed");
            bouquet.spendCurrency(giver);
            var ability = RoleSkill.getDefinitions(HabiRoles.FLOWER_GIRL).getFirst();
            var use = new RoleSkill.RoleSkillContext(giver, target.getUUID());
            var armor = SREArmorPlayerComponent.KEY.get(target);
            armor.setArmor(1);
            helper.assertTrue(shop.balance == 200 && HabiRoleItems.playerHasBouquet(giver)
                    && ability.cooldownTicks() == 600 && ability.withTarget() && ability.handler().use(use)
                    && !HabiRoleItems.playerHasBouquet(giver) && HabiRoleItems.playerHasBouquet(target)
                    && armor.getArmor() == 2 && !ability.handler().use(use), "Gift, payment or shield mismatch");
            helper.assertTrue(bouquet.onBuy(giver), "Second bouquet purchase failed");
            bouquet.spendCurrency(giver);
            helper.assertTrue(ability.handler().use(use) && !HabiRoleItems.playerHasBouquet(giver)
                    && armor.getArmor() == 2 && shop.balance == 0, "Duplicate gift stacked the shield");
            var state = FlowerGirlComponent.KEY.get(giver);
            for (int tick = 0; tick < 99; tick++) state.serverTick();
            helper.assertTrue(shop.balance == 0 && !state.highlights(target.getUUID()), "Early gift reward");
            state.serverTick();
            state.serverTick();
            helper.assertTrue(shop.balance == 50 && state.highlights(target.getUUID()), "Gift reward lost or duplicated");
            FlowerGirlComponent.revokeGifts(giver);
            helper.assertTrue(armor.getArmor() == 1 && !state.highlights(target.getUUID())
                    && !HabiRoleItems.playerHasBouquet(target), "Revocation removed unrelated armor or left a gift");
            helper.assertTrue(!NecromancerReviveSupport.onKillerConvertedAway(level, TMMRoles.KILLER, TMMRoles.CIVILIAN),
                    "Credit without a necromancer");
            game.addRole(target, SERoles.NECROMANCER, false);
            target.setGameMode(GameType.SPECTATOR);
            helper.assertTrue(!NecromancerReviveSupport.onKillerConvertedAway(level, TMMRoles.KILLER, TMMRoles.CIVILIAN),
                    "Spectator necromancer earned a credit");
            target.setGameMode(GameType.ADVENTURE);
            helper.assertTrue(!NecromancerReviveSupport.onKillerConvertedAway(level, TMMRoles.KILLER, TMMRoles.KILLER)
                    && NecromancerReviveSupport.onKillerConvertedAway(level, TMMRoles.KILLER, TMMRoles.CIVILIAN)
                    && credits.getAvailableRevives() == start + 1, "Incorrect conversion credits");
            SinAssignmentProbe.verify(helper, giver, target);
            var probe = new NormalRole(ResourceLocation.parse("appletrain_core_acceptance:pool"),
                    0xffffff, true, false, SRERole.MoodType.REAL, 20, false);
            probe.setOtherModeRole(true);
            helper.assertTrue(!SreRolePoolFilter.isCurrentModeRandomizable(probe), "Other mode leaked into pool");
            probe.setOtherModeRole(false);
            probe.addFlag(SreRolePoolFilter.REPAIR_GAMEMODE_FLAG);
            helper.assertTrue(!SreRolePoolFilter.isCurrentModeRandomizable(probe)
                    && !SreRolePoolFilter.isCurrentModeRandomizable(TMMRoles.CIVILIAN), "Invalid conversion target");
            var types = new HashSet<>();
            for (var kind : ThrownItem.values()) {
                var projectile = RoleItemActions.projectile(level, kind);
                projectile.setOwner(giver);
                helper.assertTrue(projectile.getOwner() == giver && types.add(projectile.getType()),
                        "Bad native throwable " + kind);
                projectile.discard();
            }
            var spray = offers.getLast().stack();
            helper.assertTrue(types.size() == 12 && DronePayloadHandler.classify(spray) == DronePayloadCategory.CONTROL
                    && DronePayloadHandler.nonLethalBatteryCost(spray, DronePayloadCategory.CONTROL) == 2400,
                    "Drone payload category or battery changed");
            SRE.LOGGER.info("[acceptance] flower shop, skill, revive, pool, sins and drone passed");
        } finally {
            while (credits.getAvailableRevives() > start) credits.decreaseAvailableRevives();
            game.clearRoleMap(false);
            game.setGameStatus(previous);
        }
    }
}
