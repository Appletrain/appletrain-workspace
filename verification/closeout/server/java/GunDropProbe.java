package io.wifi.starrailexpress.game;

import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.SREConfig;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import io.wifi.starrailexpress.index.TMMItems;
import io.wifi.starrailexpress.network.original.GunShootPayload;
import io.wifi.starrailexpress.util.BrokenGunDropUtils;
import io.wifi.starrailexpress.util.TrueFalseResult;
import net.fabricmc.fabric.api.networking.v1.PacketSender;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.GameType;
import org.agmas.noellesroles.game.roles.killer.executioner.ExecutionerPlayerComponent;
import org.agmas.noellesroles.game.roles.killer.executioner.ShootingFrenzyPlayerComponent;

final class GunDropProbe {
    private record Shot(ServerPlayer player) implements ServerPlayNetworking.Context {
        @Override public MinecraftServer server() { return player.serverLevel().getServer(); }
        @Override public PacketSender responseSender() { return ServerPlayNetworking.getSender(player); }
    }

    static void fire(GameTestHelper helper, boolean broken, Runnable next) {
        var level = helper.getLevel();
        var game = SREGameWorldComponent.KEY.get(level);
        var status = game.getGameStatus();
        var shooter = new TestPlayer(level, "DropShooter");
        var victim = new TestPlayer(level, "DropTarget");
        var config = SREConfig.instance();
        boolean enabled = config.enableBrokenGunDropWhenKillerShootsPlayer;
        int chance = config.brokenGunDropChanceWhenKillerShootsPlayer;
        Runnable close = () -> {
            game.removeRole(shooter);
            game.removeRole(victim);
            shooter.close();
            victim.close();
            game.setGameStatus(status);
        };
        try {
            shooter.setGameMode(GameType.ADVENTURE);
            victim.setGameMode(GameType.ADVENTURE);
            victim.teleportTo(shooter.getX(), shooter.getY(), shooter.getZ());
            game.setGameStatus(SREGameWorldComponent.GameStatus.ACTIVE);
            game.addRole(shooter, TMMRoles.ROLES.get(ResourceLocation.parse("noellesroles:executioner")), false);
            game.addRole(victim, TMMRoles.CIVILIAN, false);
            ExecutionerPlayerComponent.KEY.get(shooter).target = null;
            shooter.setItemInHand(InteractionHand.MAIN_HAND, new ItemStack(TMMItems.REVOLVER));
            config.enableBrokenGunDropWhenKillerShootsPlayer = broken;
            config.brokenGunDropChanceWhenKillerShootsPlayer = 100;
            var box = shooter.getBoundingBox().inflate(6);
            var before = level.getEntitiesOfClass(ItemEntity.class, box);
            new GunShootPayload.Receiver().receive(new GunShootPayload(victim.getId()), new Shot(shooter));
            helper.runAfterDelay(3, () -> {
                try {
                    var guns = level.getEntitiesOfClass(ItemEntity.class, box,
                            entity -> !before.contains(entity) && entity.getItem().is(TMMItems.REVOLVER));
                    helper.assertTrue(guns.size() == 1 && guns.getFirst().getItem().getCount() == 1
                            && BrokenGunDropUtils.isBrokenGun(guns.getFirst().getItem()) == broken
                            && !shooter.getMainHandItem().is(TMMItems.REVOLVER),
                            "Shot broken=" + broken + " count=" + guns.size() + " hand=" + shooter.getMainHandItem());
                    guns.getFirst().discard();
                    SRE.LOGGER.info("[acceptance] shot broken={} count=1", broken);
                } finally {
                    close.run();
                }
                next.run();
            });
        } catch (RuntimeException | Error failure) {
            close.run();
            throw failure;
        } finally {
            config.enableBrokenGunDropWhenKillerShootsPlayer = enabled;
            config.brokenGunDropChanceWhenKillerShootsPlayer = chance;
        }
    }

    static void verify(GameTestHelper helper, ServerPlayer shooter, ServerPlayer victim, boolean production) {
        var level = helper.getLevel();
        var game = SREGameWorldComponent.KEY.get(level);
        var role = TMMRoles.ROLES.get(ResourceLocation.parse("noellesroles:executioner"));
        helper.assertTrue(role != null, "Missing executioner");
        game.addRole(shooter, role, false);
        var target = ExecutionerPlayerComponent.KEY.get(shooter);
        var state = ShootingFrenzyPlayerComponent.KEY.get(shooter);
        var oldTarget = target.target;
        boolean oldFrenzy = state.inFrenzy;
        try {
            for (boolean hit : new boolean[]{false, true}) {
                target.target = hit ? victim.getUUID() : shooter.getUUID();
                for (boolean frenzy : new boolean[]{false, true}) {
                    state.inFrenzy = frenzy;
                    for (var original : TrueFalseResult.values()) {
                        var expected = !production ? original : hit || frenzy ? TrueFalseResult.FALSE : TrueFalseResult.TRUE;
                        var actual = ProductionBalance.gunDrop(shooter, victim, original);
                        helper.assertTrue(actual == expected, "Gun drop target=" + hit + " frenzy=" + frenzy
                                + " original=" + original + " result=" + actual);
                    }
                }
            }
        } finally {
            target.target = oldTarget;
            state.inFrenzy = oldFrenzy;
        }
        SRE.LOGGER.info("[acceptance] T25 target, frenzy and three original decisions passed");
        var box = shooter.getBoundingBox().inflate(3);
        var before = level.getEntitiesOfClass(ItemEntity.class, box).size();
        var broken = BrokenGunDropUtils.dropBrokenGun(shooter, false);
        helper.assertTrue(broken != null && BrokenGunDropUtils.isBrokenGun(broken.getItem())
                && !BrokenGunDropUtils.shouldBreakKillerGunOnGunKill(game, shooter, victim, broken.getItem())
                && level.getEntitiesOfClass(ItemEntity.class, box).size() == before + 1, "Expected one broken gun");
        broken.discard();
        SRE.LOGGER.info("[acceptance] T26 broken gun passed");
    }
}
