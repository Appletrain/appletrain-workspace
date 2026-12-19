package test;

import com.habitrain.core.client.gui.AppleInventoryPlayerStrip;
import io.wifi.starrailexpress.api.role.RoleSeats;
import io.wifi.starrailexpress.client.gui.NocturnalBlackoutLighting;
import io.wifi.starrailexpress.client.gui.TrainHudChrome;
import io.wifi.starrailexpress.client.gui.screen.ingame.LimitedInventoryScreen;
import io.wifi.starrailexpress.contract.client.BlackoutPresentation;
import io.wifi.starrailexpress.contract.client.PlayerSeat;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.components.Button;
import net.minecraft.world.item.Items;
import org.agmas.noellesroles.client.widget.*;
import java.util.List;
import java.util.UUID;

/** Construct the real widgets on the render thread, without dispatching any action to the server. */
final class PairRoleViews {
    static void verify(Minecraft client) {
        var actor = client.player;
        var id = actor.getUUID();
        var info = client.getConnection().getPlayerInfo(id);
        var screen = new LimitedInventoryScreen(actor);
        var callback = new MorticianScreenCallback() {
            public void setSelectedPlayer(UUID target) { throw new AssertionError("Unexpected selection"); }
            public void setSelectedDeathReason(String reason) { throw new AssertionError("Unexpected reason"); }
        };
        var targets = List.<Button>of(
                new AmonPlayerWidget(screen, 0, 0, info),
                new BodymakerPlayerWidget(screen, 0, 0, id, info, callback),
                new ExamplerPlayerWidget(screen, 0, 0, info),
                new LengxiaoPlayerWidget(screen, 0, 0, id, info, client.level, 0),
                new ManipulatorPlayerWidget(screen, 0, 0, info),
                new MorphlingPlayerWidget(screen, 0, 0, info),
                new PartyKillerPlayerWidget(screen, 0, 0, info),
                new ShikieikiPlayerWidget(screen, 0, 0, id, info, client.level, 0),
                new SilencerPlayerWidget(screen, 0, 0, info),
                new SwapperPlayerWidget(screen, 0, 0, info),
                new VoodooPlayerWidget(screen, 0, 0, id, info, client.level, 0),
                new WarlockDomainWidget(screen, 0, 0, info),
                new WizardShieldWidget(screen, 0, 0, info));
        for (var button : targets) {
            if (RoleSeats.kind(button) != PlayerSeat.Kind.PLAYER || !AppleInventoryPlayerStrip.isAdoptableTargetButton(button)
                    || !(RoleSeats.inspect(button, actor, ignored -> true) instanceof PlayerSeat.Target view)
                    || view.info() != info || (button instanceof ShikieikiPlayerWidget && !view.dimmed())) {
                throw new AssertionError("Wrong target projection " + button.getClass());
            }
        }
        var reason = new BodymakerDeathReasonWidget(screen, 0, 0, Items.PAPER.getDefaultInstance(), "test:reason", id);
        var execution = new ExecutionerPlayerWidget(0, 0, actor, 0);
        if (RoleSeats.kind(reason) != PlayerSeat.Kind.DEATH_REASON
                || RoleSeats.kind(execution) != PlayerSeat.Kind.EXECUTION_TARGET
                || !AppleInventoryPlayerStrip.isAdoptableTargetButton(reason)
                || !AppleInventoryPlayerStrip.isAdoptableTargetButton(execution)
                || !(RoleSeats.inspect(reason, actor, ignored -> false) instanceof PlayerSeat.Plaque item)
                || !item.icon().is(Items.PAPER)
                || !(RoleSeats.inspect(execution, actor, ignored -> false) instanceof PlayerSeat.Plaque player)
                || !player.skin().equals(actor.getSkin().texture())) throw new AssertionError("Missing plaque");
        try {
            BlackoutPresentation.update(0.5f, 0.2f, 0.3f, 0.4f, true);
            if (NocturnalBlackoutLighting.getBlackoutBlend() != 0.5f || !NocturnalBlackoutLighting.isHunterNightVision()
                    || TrainHudChrome.getEmergencyBlackoutBlend() != 0.5f) throw new AssertionError("Blackout phase");
        } finally {
            BlackoutPresentation.reset();
        }
        if (NocturnalBlackoutLighting.getBlackoutBlend() != 0 || TrainHudChrome.getEmergencyBlackoutBlend() != 0)
            throw new AssertionError("Blackout reset");
    }
}
