package io.wifi.starrailexpress.api.registry;

import net.minecraft.core.component.DataComponentMap;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.Item;

import java.util.Optional;
import java.util.function.Consumer;

/**
 * Scoped, capability-checked execution context passed to RoleSkillHandler and engine hooks.
 * Eliminates private reflection (SREPlayerShopComponent.KEY, TrainVoicePlugin.SERVER_API)
 * and duplicate ItemCooldowns access wideners across L3/L4 addons.
 */
public interface RoleActionContext {

    ServerPlayer player();

    ServerLevel level();

    ResourceLocation roleId();

    DataComponentMap roleComponents();

    /**
     * Read-only sparse state lookup.
     * Guaranteed NEVER to allocate or trigger network delta sync when absent.
     */
    <C> Optional<C> peekState(ResourceLocation sparseSlotId, Class<C> stateType);

    /**
     * Mutates or initializes sparse state and marks the slot dirty for delta sync.
     */
    <C> void editState(ResourceLocation sparseSlotId, Class<C> stateType, Consumer<C> mutator);

    /**
     * Routes through unified RoleChangeService, enforcing target's sre:role_change_policy
     * (replaces direct RoleUtils.changeRole calls and qihai's dual lock Mixins).
     */
    RoleChangeOutcome requestRoleChange(ServerPlayer target, ResourceLocation newRoleId, String reason);

    /**
     * Audited economy accounting contract (replaces reflection into SREPlayerShopComponent).
     */
    boolean trySpendCoins(int amount, String ledgerReason);

    void grantCoins(int amount, String ledgerReason);

    /**
     * Public cooldown query & scaled application (replaces ItemCooldowns access wideners).
     */
    int remainingCooldownTicks(Item item);

    void applyCooldownWithRoleRules(Item item, int baseTicks);

    /**
     * Safe Simple Voice Chat group bridge (replaces reflection into TrainVoicePlugin.SERVER_API).
     */
    Optional<VoiceChannelBridge> voiceBridge();

    enum RoleChangeOutcome {
        APPLIED,
        VETOED_BY_TARGET_POLICY,
        INVALID_TARGET_OR_ROUND_STATE
    }

    interface VoiceChannelBridge {
        void joinIsolatedChannel(ResourceLocation channelKey, boolean spectatorMutedInReplay);

        void leaveIsolatedChannel();
    }
}
