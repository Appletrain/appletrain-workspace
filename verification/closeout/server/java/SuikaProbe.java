package io.wifi.starrailexpress.game;

import com.bjs.rolepack.role.BingSuikaRole;
import com.bjs.rolepack.role.SuikaRoleProvider;
import com.bjs.rolepack.role.SuikaStateProbe;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.SREAbilityPlayerComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.ai.attributes.AttributeModifier;
import net.minecraft.world.entity.ai.attributes.Attributes;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import org.agmas.harpymodloader.events.ResetPlayerEvent;
import org.agmas.noellesroles.init.FunnyItems;
import org.agmas.noellesroles.init.ModEffects;
import org.agmas.noellesroles.utils.RoleUtils;

import java.util.List;

final class SuikaProbe {
    private static final ResourceLocation BIG = ResourceLocation.parse("b_js:suika_big");
    private static final ResourceLocation SMALL = ResourceLocation.parse("b_js:suika_small");

    static void verify(GameTestHelper helper, List<TestPlayer> actors, int round) {
        var level = helper.getLevel();
        var game = SREGameWorldComponent.KEY.get(level);
        var actor = actors.getFirst();
        var bystander = actors.get(1);
        var role = SuikaRoleProvider.SUIKA_ROLE;
        SuikaStateProbe.released(helper, actor);
        var skills = RoleSkill.getDefinitions(role);
        helper.assertTrue(skills.size() == 2 && skills.getFirst().id().equals(BIG)
                && !skills.getFirst().shifted() && skills.getLast().id().equals(SMALL) && skills.getLast().shifted()
                && skills.stream().allMatch(d -> d.showOnHud() && !d.withTarget() && d.cooldownTicks() == 1200
                && RoleSkill.getSkillEntry(d.id()).orElseThrow().roleId().equals(role.identifier())), "Suika skill catalog");
        RoleUtils.changeRole(actor, role, false, false);
        actor.removeEffect(ModEffects.SAFE_TIME);
        actor.removeEffect(ModEffects.SKILL_BANED);
        actor.removeEffect(ModEffects.SKILL_FREEZED);
        var ability = SREAbilityPlayerComponent.KEY.get(actor);
        var wallet = SREPlayerShopComponent.KEY.get(actor);
        int balance = wallet.balance;
        game.isSkillAvailable = false;
        helper.assertTrue(!RoleSkill.beginUse(actor) && !shiftG(actor)
                && ability.canUseSkill(BIG) && ability.canUseSkill(SMALL) && wallet.balance == balance, "Disabled cast");
        game.isSkillAvailable = true;
        helper.assertTrue(RoleSkill.beginUseWithTarget(actor, bystander.getUUID()), "Normal key blocked="
                + RoleSkill.blockForSpectator(actor) + " effects=" + actor.getActiveEffects());
        helper.assertTrue(BingSuikaRole.isBigScale(actor) && !RoleSkill.beginUse(actor)
                && ability.canUseSkill(SMALL), "Normal key / independent CD");
        role.serverTick(actor);
        helper.assertTrue(actor.hasEffect(ModEffects.NO_COLLIDE), "No big effect");
        SuikaStateProbe.seed(helper, actor, bystander.getUUID());
        boolean shifted = shiftG(actor);
        SRE.LOGGER.info("[acceptance] shifted={} small={} effects={} cd={}/{} uses={}/{} balance={}/{}", shifted,
                BingSuikaRole.isSmallScale(actor), actor.getActiveEffects(), ability.getSkillState(BIG).cooldown,
                ability.getSkillState(SMALL).cooldown, ability.getCastCount(BIG), ability.getCastCount(SMALL), balance, wallet.balance);
        boolean correct = shifted && BingSuikaRole.isSmallScale(actor)
                && !actor.hasEffect(ModEffects.NO_COLLIDE) && !shiftG(actor)
                && ability.getSkillState(BIG).cooldown == 1200 && ability.getSkillState(SMALL).cooldown == 1200
                && ability.getCastCount(BIG) == 1 && ability.getCastCount(SMALL) == 1
                && wallet.balance == balance;
        helper.assertTrue(correct, "Shift key / duplicate charge");
        if (round == 0) SRE.LOGGER.info("[acceptance] T23 keys, HUD, cooldowns and blocked casts passed");
        role.serverTick(actor);
        var scale = actor.getAttribute(Attributes.SCALE);
        var other = new AttributeModifier(SRE.id("suika_probe"), 0.07, AttributeModifier.Operation.ADD_VALUE);
        scale.addTransientModifier(other);
        var pill = new ItemStack(FunnyItems.SUIKA_PILL);
        pill.finishUsingItem(level, actor);
        SuikaStateProbe.restored(helper, actor);
        boolean preserved = scale.hasModifier(other.id());
        role.serverTick(actor);
        helper.assertTrue(pill.isEmpty() && !BingSuikaRole.isSmallScale(actor) && !actor.hasEffect(MobEffects.MOVEMENT_SPEED)
                && !ability.canUseSkill(BIG), "Pill must restore form without refreshing skill");
        BingSuikaRole.addBigScale(actor);
        role.serverTick(actor);
        SuikaStateProbe.seed(helper, actor, bystander.getUUID());
        var spawn = actor.position();
        if (round == 1) {
            var bigPill = new ItemStack(FunnyItems.SUIKA_PILL);
            bigPill.finishUsingItem(level, actor);
            SuikaStateProbe.restored(helper, actor);
            BingSuikaRole.addSmallScale(actor);
        }
        var cookie = CommonListenerCookie.createInitial(actor.getGameProfile(), false);
        ServerPlayConnectionEvents.DISCONNECT.invoker().onPlayDisconnect(actor.connection, level.getServer());
        SuikaStateProbe.released(helper, actor);
        helper.assertTrue(!actor.hasEffect(ModEffects.NO_COLLIDE) && !actor.hasEffect(MobEffects.MOVEMENT_SPEED)
                && !actor.hasEffect(MobEffects.MOVEMENT_SLOWDOWN), "Disconnect left effects on saved entity");
        actor.close();
        var back = new TestPlayer(level, cookie);
        actors.set(0, back);
        var fresh = SREAbilityPlayerComponent.KEY.get(back);
        SRE.LOGGER.info("[acceptance] Suika reconnect role={} big={} small={} cooldowns={}/{} slow={} pill_preserved={}",
                game.getRole(back), BingSuikaRole.isBigScale(back), BingSuikaRole.isSmallScale(back),
                fresh.getSkillState(BIG).cooldown, fresh.getSkillState(SMALL).cooldown,
                back.hasEffect(MobEffects.MOVEMENT_SLOWDOWN), preserved);
        helper.assertTrue(game.getRole(back) == role && !BingSuikaRole.isBigScale(back) && !BingSuikaRole.isSmallScale(back)
                && fresh.getSkillState(BIG).cooldown == 0 && fresh.getSkillState(SMALL).cooldown == 0, "Reconnect policy");
        helper.assertTrue(preserved, "Pill removed unrelated scale");
        SuikaStateProbe.released(helper, back);
        if (back.isSpectator()) GameUtils.revivePlayer(back, spawn.x, spawn.y, spawn.z);
        for (boolean big : List.of(true, false)) {
            RoleUtils.changeRole(back, role, false, false);
            if (big) BingSuikaRole.addBigScale(back); else BingSuikaRole.addSmallScale(back);
            SuikaStateProbe.seed(helper, back, bystander.getUUID());
            RoleUtils.changeRole(back, TMMRoles.KILLER, false, false);
            SuikaStateProbe.released(helper, back);
            RoleUtils.changeRole(back, role, false, false);
            if (big) BingSuikaRole.addBigScale(back); else BingSuikaRole.addSmallScale(back);
            SuikaStateProbe.seed(helper, back, bystander.getUUID());
            ResetPlayerEvent.EVENT.invoker().resetPlayer(back);
            ResetPlayerEvent.EVENT.invoker().resetPlayer(back);
            SuikaStateProbe.released(helper, back);
        }
        BingSuikaRole.addBigScale(back);
        SuikaStateProbe.seed(helper, back, bystander.getUUID());
        back.getCooldowns().addCooldown(Items.COMMAND_BLOCK, 40);
        RoleUtils.changeRole(back, TMMRoles.KILLER, false, false);
        helper.assertTrue(back.getCooldowns().isOnCooldown(Items.COMMAND_BLOCK), "Replaced cooldown lost");
        back.getCooldowns().removeCooldown(Items.COMMAND_BLOCK);
        RoleUtils.changeRole(back, role, false, false);
        if (round == 0) BingSuikaRole.addBigScale(back); else BingSuikaRole.addSmallScale(back);
        SuikaStateProbe.seed(helper, back, bystander.getUUID());
        helper.assertTrue(!BingSuikaRole.isBigScale(bystander) && !BingSuikaRole.isSmallScale(bystander), "Bystander changed");
    }

    static void settled(GameTestHelper helper, TestPlayer player, int round) {
        SuikaStateProbe.released(helper, player);
        if (round == 1) {
            SRE.LOGGER.info("[acceptance] T21 both forms, pills, role loss, repeated reset and settlement passed");
            SRE.LOGGER.info("[acceptance] T22 same UUID disconnect, fresh slot and two rounds passed");
        }
    }

    private static boolean shiftG(TestPlayer player) {
        player.setShiftKeyDown(true);
        try {
            return RoleSkill.beginUseShifted(player);
        } finally {
            player.setShiftKeyDown(false);
        }
    }
}
