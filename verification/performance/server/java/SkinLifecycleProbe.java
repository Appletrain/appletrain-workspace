package io.wifi.starrailexpress.game;

import com.habitrain.lottery.bridge.DisguiseIdentityBridge;
import com.habitrain.lottery.bridge.SkinStateCoordinator;
import com.habitrain.lottery.mail.MailReward;
import com.habitrain.lottery.mail.MailService;
import com.habitrain.lottery.skin.SkinComponents;
import com.habitrain.lottery.storage.PlayerLotteryStore;
import com.habitrain.lottery.storage.WorldLotteryPaths;
import com.mojang.authlib.GameProfile;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.game.LifecycleGameTest.TestPlayer;
import net.fabricmc.fabric.api.networking.v1.ServerPlayConnectionEvents;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.StandardOpenOption;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;

/** Functional check only. Observe the END_SERVER_TICK cache in a separate, disposable GameTest process. */
final class SkinLifecycleProbe {
    private final GameTestHelper helper;
    private final PlayerLotteryStore store = PlayerLotteryStore.get();
    private final UUID id = UUID.randomUUID();
    private final Map<UUID, Long> cache;
    private TestPlayer player;

    @SuppressWarnings("unchecked")
    SkinLifecycleProbe(GameTestHelper helper) throws ReflectiveOperationException {
        this.helper = helper;
        var field = SkinStateCoordinator.class.getDeclaredField("LAST_INVENTORY");
        field.setAccessible(true);
        cache = (Map<UUID, Long>) field.get(null);
    }

    private TestPlayer join(UUID uuid) {
        return new TestPlayer(helper.getLevel(), CommonListenerCookie.createInitial(new GameProfile(uuid, "SkinProbe"), false));
    }

    private void disconnect() {
        ServerPlayConnectionEvents.DISCONNECT.invoker().onPlayDisconnect(player.connection, helper.getLevel().getServer());
        player.close();
        helper.assertTrue(!cache.containsKey(player.getUUID()), "Leaked a disconnected player's fingerprint");
    }

    private void verify(String stage) {
        var inventory = player.getInventory();
        var identity = DisguiseIdentityBridge.resolveServer(player);
        long hash = 1125899906842597L;
        hash = hash * 31 + identity.kind().ordinal();
        hash = hash * 31 + (identity.psychoMode() ? 1 : 0);
        hash = hash * 31 + Objects.hashCode(identity.targetUuid());
        hash = hash * 31 + inventory.getContainerSize();
        for (int i = 0; i < inventory.getContainerSize(); i++) {
            ItemStack stack = inventory.getItem(i);
            hash = hash * 31 + i;
            if (stack == null || stack.isEmpty()) continue;
            hash = hash * 31 + Item.getId(stack.getItem());
            hash = hash * 31 + stack.getCount();
            hash = hash * 31 + Objects.hashCode(stack.get(SkinComponents.SKIN));
            hash = hash * 31 + Objects.hashCode(stack.get(SkinComponents.CUSTOM_SOUND));
        }
        helper.assertTrue(Objects.equals(hash, cache.get(id)), "Unexpected fingerprint after " + stage);
    }

    void run() {
        player = join(id);
        helper.assertTrue(!store.isLoadFailed(id), "Unexpected load failure");
        player.getInventory().setItem(40, new ItemStack(Items.APPLE, 2));
        helper.runAfterDelay(3, () -> {
            verify("join");
            SREGameWorldComponent.KEY.get(helper.getLevel()).addRole(player, TMMRoles.KILLER, false);
            player.getInventory().getItem(40).setCount(3);
            helper.runAfterDelay(2, this::rollback);
        });
    }

    private void rollback() {
        verify("role change");
        int balance = store.getGreenApples(id);
        SkinStateCoordinator.forget(id);
        boolean granted = MailService.grantTransactional(player, List.of(MailReward.greenApples(-balance - 1)));
        helper.assertTrue(!granted && store.getGreenApples(id) == balance, "Expected compensated reward failure");
        verify("mail rollback");
        disconnect();
        player = join(id);
        player.getInventory().setItem(36, new ItemStack(Items.LEATHER_BOOTS));
        helper.runAfterDelay(3, this::corrupt);
    }

    private void corrupt() {
        verify("reconnect");
        disconnect();
        UUID broken = UUID.randomUUID();
        var file = WorldLotteryPaths.playerFile(broken);
        try {
            Files.writeString(file, "{incomplete", StandardOpenOption.CREATE_NEW);
        } catch (IOException e) {
            throw new AssertionError("Cannot prepare corrupt profile", e);
        }
        player = join(broken);
        helper.runAfterDelay(3, () -> {
            helper.assertTrue(store.isLoadFailed(broken), "Expected corrupt profile guard");
            helper.assertTrue(!cache.containsKey(broken), "Cached a fingerprint after a failed load");
            disconnect();
            helper.assertTrue(Files.notExists(file), "Replaced a quarantined profile with defaults");
            System.out.println("[SkinLifecycle] role, rollback, disconnect, reconnect, corrupt profile passed");
            helper.succeed();
        });
    }
}
