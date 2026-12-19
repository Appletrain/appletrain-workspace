package com.habitrain.core.game.sre.role.sins;

import io.wifi.starrailexpress.api.SRERole;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.player.Player;
import org.agmas.harpymodloader.Harpymodloader;
import java.util.LinkedHashMap;

public final class SinAssignmentProbe {
    public static void verify(GameTestHelper helper, ServerPlayer first, ServerPlayer second) {
        var draft = new LinkedHashMap<Player, SRERole>();
        draft.put(first, SevenSins.LUST);
        draft.put(second, SevenSins.WRATH);
        SevenSinsMutex.beforeAssign(helper.getLevel(), draft);
        helper.assertTrue(!SevenSins.isSin(draft.get(first)) && draft.get(second) == SevenSins.WRATH,
                "Natural Lust or Wrath selection changed");
        var forced = Harpymodloader.FORCED_MODDED_ROLE_FLIP;
        var old = forced.put(first.getUUID(), SevenSins.LUST);
        try {
            draft.put(first, SevenSins.LUST);
            SevenSinsMutex.beforeAssign(helper.getLevel(), draft);
            helper.assertTrue(draft.get(first) == SevenSins.LUST && !SevenSins.isSin(draft.get(second)),
                    "Forced Lust did not retain the unique slot");
        } finally {
            if (old == null) forced.remove(first.getUUID());
            else forced.put(first.getUUID(), old);
        }
    }
}
