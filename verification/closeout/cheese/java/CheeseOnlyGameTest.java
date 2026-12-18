package io.wifi.starrailexpress.game;

import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.world.level.GameType;

public final class CheeseOnlyGameTest implements FabricGameTest {
    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 200)
    public void optionalCowboy(GameTestHelper helper) {
        helper.assertTrue(ProductionBalance.preset() == null && ProductionBalance.enabled() ==
                "PRODUCTION_V5".equals(System.getProperty("closeout.profile")), "Unexpected preset without override");
        try (var player = new TestPlayer(helper.getLevel(), "CheeseProbe")) {
            player.setGameMode(GameType.ADVENTURE);
            com.cheese.rolepack.role.OtakuProbe.verify(helper, player, false);
        }
        helper.succeed();
    }
}
