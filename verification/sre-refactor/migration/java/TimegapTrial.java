package io.wifi.starrailexpress.game;

import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.SREAbilityPlayerComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.Item;
import net.minecraft.world.phys.Vec3;
import org.agmas.noellesroles.init.ModEffects;
import org.agmas.noellesroles.utils.RoleUtils;
import org.agmas.timegap.cca.TimeGapComponents;
import org.agmas.timegap.init.ModItems;
import org.agmas.timegap.logic.VendelaProjectionHandler;

import java.util.Set;
import java.util.stream.Collectors;

import static io.wifi.starrailexpress.game.MigrationGameTest.REWIND;
import static io.wifi.starrailexpress.game.MigrationGameTest.SLOT;
import static io.wifi.starrailexpress.game.MigrationGameTest.VENDELA;

final class TimegapTrial {
    private TimegapTrial() {}

    static void assign(GameTestHelper helper, ServerPlayer actor) {
        var role = TMMRoles.getRole(SLOT);
        RoleUtils.changeRole(actor, role, false, false);
        helper.assertTrue(SREGameWorldComponent.KEY.get(actor.level()).getRole(actor) == role,
                "Time slot assignment failed");
    }

    private static int offer(Item icon) {
        var entries = ShopContent.getShopEntries(VENDELA);
        int index = -1;
        for (int i = 0; i < entries.size(); i++) {
            if (!entries.get(i).stack().is(icon)) continue;
            if (index != -1) throw new IllegalStateException("Duplicate offer " + icon);
            index = i;
        }
        if (index == -1) throw new IllegalStateException("Missing offer " + icon);
        return index;
    }

    private static void rewind(GameTestHelper helper, ServerPlayer actor) {
        var history = TimeGapComponents.getTimeSlot(actor).getSnapshot5s();
        helper.assertTrue(history != null && actor.level().dimension().equals(history.dim()), "No position history");
        Vec3 saved = new Vec3(history.x(), history.y(), history.z());
        actor.teleportTo(history.x() + 3, history.y(), history.z());
        helper.assertTrue(actor.position().distanceTo(saved) > 2.9, "No displacement");
        var ability = SREAbilityPlayerComponent.KEY.get(actor);
        SREGameWorldComponent.KEY.get(actor.level()).isSkillAvailable = true;
        actor.removeEffect(ModEffects.SAFE_TIME);
        actor.removeEffect(ModEffects.SKILL_BANED);
        actor.removeEffect(ModEffects.SKILL_FREEZED);
        int casts = ability.getCastCount(REWIND);
        helper.assertTrue(RoleSkill.beginUse(actor), "Rewind refused");
        helper.assertTrue(actor.position().distanceTo(saved) < 0.001 && ability.getCastCount(REWIND) == casts + 1
                && ability.getSkillState(REWIND).cooldown == 3000, "Incorrect rewind or cost");
        actor.teleportTo(history.x() + 1, history.y(), history.z());
        helper.assertTrue(!RoleSkill.beginUse(actor) && ability.getCastCount(REWIND) == casts + 1
                && actor.position().distanceTo(saved) > 0.9, "Cooldown did not block second rewind");
    }

    private static SREPlayerShopComponent shop(GameTestHelper helper, ServerPlayer buyer) {
        RoleUtils.changeRole(buyer, TMMRoles.getRole(VENDELA), false, false);
        helper.assertTrue(SREGameWorldComponent.KEY.get(buyer.level()).getRole(buyer) == TMMRoles.getRole(VENDELA),
                "Vendela assignment failed");
        var wallet = SREPlayerShopComponent.KEY.get(buyer);
        buyer.removeEffect(ModEffects.SAFE_TIME);
        wallet.initializeBalance(1200);
        return wallet;
    }

    static void checkBoundaries(GameTestHelper helper, ServerPlayer actor, ServerPlayer buyer) {
        // First tick of another round. The role has not yet recorded a position in this round.
        actor.teleportTo(21.5, -60, 1.5);
        assign(helper, actor);
        SREGameWorldComponent.KEY.get(actor.level()).isSkillAvailable = true;
        actor.removeEffect(ModEffects.SAFE_TIME);
        actor.removeEffect(ModEffects.SKILL_BANED);
        actor.removeEffect(ModEffects.SKILL_FREEZED);
        var before = actor.position();
        var ability = SREAbilityPlayerComponent.KEY.get(actor);
        int casts = ability.getCastCount(REWIND);
        var snapshot = TimeGapComponents.getTimeSlot(actor).getSnapshot5s();
        boolean stale = snapshot != null && before.distanceTo(new Vec3(snapshot.x(), snapshot.y(), snapshot.z())) > 0.01;
        boolean cast = RoleSkill.beginUse(actor);
        boolean jumped = actor.position().distanceTo(before) > 0.01;
        boolean consumed = ability.getCastCount(REWIND) != casts;

        // Keep the buyer as the only recorded player, even if the first check failed.
        actor.teleportTo(21.5, -60, 1.5);
        var wallet = shop(helper, buyer);
        int cost = wallet.getTotalCost();
        wallet.tryBuy(offer(ModItems.ANCHOR));
        var records = TimeGapComponents.getRecord(buyer);
        helper.assertTrue(records.getSnapshots().size() == 1
                && records.getSnapshots().getFirst().uuid().equals(buyer.getUUID())
                && wallet.balance == 1100 && wallet.getTotalCost() == cost + 100, "Need a self-only anchor");
        buyer.teleportTo(8.5, -60, 1.5);
        Vec3 moved = buyer.position();
        helper.assertTrue(Math.abs(moved.x - records.getSnapshots().getFirst().x()) > 2, "Need buyer movement");
        wallet.tryBuy(offer(ModItems.HOURGLASS));
        boolean movedOnFailure = buyer.position().distanceTo(moved) > 0.01;
        boolean session = VendelaProjectionHandler.get(buyer.getUUID()) != null;
        boolean paid = wallet.balance != 1100 || wallet.getTotalCost() != cost + 100 || records.isHourglassUsed();
        wallet.tryBuy(offer(ModItems.HOURGLASS));
        boolean retryChanged = buyer.position().distanceTo(moved) > 0.01 || wallet.balance != 1100
                || wallet.getTotalCost() != cost + 100 || records.isHourglassUsed()
                || VendelaProjectionHandler.get(buyer.getUUID()) != null;
        helper.assertTrue(!stale && !cast && !jumped && !consumed && !movedOnFailure && !session && !paid && !retryChanged,
                "History stale=" + stale + " cast=" + cast + " jumped=" + jumped
                        + " consumed=" + consumed + " rejectedMove=" + movedOnFailure + " session=" + session
                        + " paid=" + paid + " retryChanged=" + retryChanged);
        var component = TimeGapComponents.getTimeSlot(actor);
        component.serverTick();
        actor.teleportTo(before.x + 2, before.y, before.z);
        component.serverTick();
        var first = component.getSnapshot5s();
        helper.assertTrue(first != null && before.distanceTo(new Vec3(first.x(), first.y(), first.z())) < 0.001,
                "A short new-round history must use the earliest current position");
    }

    static Runnable exercise(GameTestHelper helper, ServerPlayer actor, ServerPlayer buyer) {
        rewind(helper, actor);
        var wallet = shop(helper, buyer);
        int cost = wallet.getTotalCost();
        int anchor = offer(ModItems.ANCHOR);
        int glass = offer(ModItems.HOURGLASS);
        var record = TimeGapComponents.getRecord(buyer);
        var buyerId = buyer.getUUID();
        var actorId = actor.getUUID();
        Vec3 saved = buyer.position();
        wallet.tryBuy(glass);
        helper.assertTrue(wallet.balance == 1200 && wallet.getTotalCost() == cost
                && !record.hasRecord() && VendelaProjectionHandler.get(buyerId) == null, "Hourglass without anchor");
        wallet.tryBuy(anchor);
        helper.assertTrue(record.getSnapshots().stream().map(s -> s.uuid()).collect(Collectors.toSet())
                .equals(Set.of(actorId, buyerId)) && record.getSnapshots().size() == 2,
                "Incomplete anchor, entries " + record.getSnapshots().size() + ", balance " + wallet.balance);
        buyer.teleportTo(saved.x + 3, saved.y, saved.z);
        wallet.tryBuy(anchor);
        helper.assertTrue(wallet.balance == 1100 && wallet.getTotalCost() == cost + 100
                && buyer.position().distanceTo(saved) > 2.9, "Duplicate anchor purchase");
        wallet.tryBuy(glass);
        var session = VendelaProjectionHandler.get(buyerId);
        helper.assertTrue(session != null && session.projections.size() == 1 && record.isHourglassUsed()
                && buyer.position().distanceTo(saved) < 0.001, "Failed projection or buyer rewind");
        var projection = session.projections.getFirst();
        helper.assertTrue(projection.getOwnerUuid().orElseThrow().equals(actorId)
                && buyerId.equals(projection.getCreatorUuid()) && !projection.isRemoved(), "Wrong projection owner");
        wallet.tryBuy(glass);
        helper.assertTrue(VendelaProjectionHandler.get(buyerId) == session && wallet.balance == 700
                && wallet.getTotalCost() == cost + 500, "Duplicate or missing hourglass charge");
        helper.assertTrue(buyer.getInventory().countItem(ModItems.HOURGLASS) == 0
                && buyer.getInventory().countItem(ModItems.ANCHOR) == 0, "Icon granted as an item");
        return () -> {
            helper.assertTrue(VendelaProjectionHandler.get(buyerId) == null && projection.isRemoved()
                    && !record.hasRecord() && !record.isHourglassUsed(), "Projection or purchase state survived stop");
            helper.assertTrue(actor.isAlive() && buyer.isAlive(), "Unmarked player died");
        };
    }
}
