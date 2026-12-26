package test;

import com.habi.roleport.role.component.moon_duel.MoonDuelWorldComponent;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.minecraft.nbt.CompoundTag;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.UUID;

/** Verify the actual round view after safe time, without changing server state or the mirror. */
public final class MoonDuelCheck implements ClientModInitializer {
    private boolean checked;

    @Override public void onInitializeClient() {
        ClientTickEvents.END_CLIENT_TICK.register(game -> {
            if (checked || game.level == null || game.player == null) return;
            var view = MoonDuelWorldComponent.get(game.level);
            if (view == null) return;
            var registry = game.level.registryAccess();
            var before = new CompoundTag();
            view.writeToNbt(before, registry);
            if (!before.getBoolean("initialized") || view.isMoonDuelActive()) {
                throw new AssertionError("Expected an initialized round without duelists");
            }
            var example = before.copy();
            UUID vampire = game.player.getUUID();
            UUID werewolf = new UUID(1, 2);
            example.putBoolean("moonDuelActive", true);
            example.putInt("duelTimeRemaining", 100);
            example.putUUID("vampireUUID", vampire);
            example.putUUID("werewolfUUID", werewolf);
            view.readFromNbt(example, registry);
            if (!view.isDuelist(vampire) || !view.isDuelist(werewolf)
                    || view.isDuelist(new UUID(3, 4)) || view.getDuelTimeRemaining() != 100) {
                throw new AssertionError("Duelist selection or timer changed");
            }
            for (int i = 0; i < 100; i++) {
                var next = MoonDuelWorldComponent.get(game.level);
                var actual = new CompoundTag();
                next.writeToNbt(actual, registry);
                if (next == view || !actual.equals(before) || next.isDuelist(vampire)) {
                    throw new AssertionError("Client mutation escaped into the round cache");
                }
            }
            int timer = before.getInt("duelTimeRemaining");
            long bytes = ThreadAllocations.measure(1000, 2000, () -> {
                var state = MoonDuelWorldComponent.get(game.level);
                if (state == null || state.isMoonDuelActive() || state.getDuelTimeRemaining() != timer) {
                    throw new AssertionError("Unexpected state during repeated reads");
                }
            });
            try {
                Files.writeString(Path.of("duel.json"), "{\"isolatedReads\":100,\"measuredReads\":2000,"
                        + "\"allocatedBytes\":" + bytes + "}");
                checked = true;
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        });
    }
}
