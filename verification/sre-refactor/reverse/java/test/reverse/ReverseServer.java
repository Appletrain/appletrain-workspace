package test.reverse;

import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.SREConfig;
import io.wifi.starrailexpress.api.SREGameModes;
import io.wifi.starrailexpress.api.replay.GameReplayData;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SREPlayerShopComponent;
import io.wifi.starrailexpress.content.command.NetworkStatsCommand;
import io.wifi.starrailexpress.contract.economy.EconomyEvents;
import io.wifi.starrailexpress.contract.match.GameLifecycleEvents;
import io.wifi.starrailexpress.game.GameUtils;
import io.wifi.starrailexpress.game.ShopContent;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import io.wifi.starrailexpress.network.NetworkStatistics;
import net.fabricmc.api.DedicatedServerModInitializer;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.fabricmc.fabric.api.networking.v1.ServerPlayNetworking;
import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.phys.AABB;
import org.agmas.noellesroles.game.roles.innocence.singer.SingerPlayerComponent;
import org.agmas.noellesroles.init.ModEffects;
import org.agmas.noellesroles.init.ModItems;
import org.agmas.noellesroles.role.ModRoles;

import java.net.InetAddress;
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;

import static test.reverse.Signals.*;

/** Built against the new sources, but every server-side reference also exists on the old pair. */
public final class ReverseServer implements FabricGameTest, DedicatedServerModInitializer {
    private final ConcurrentLinkedQueue<Receipt> receipts = new ConcurrentLinkedQueue<>();
    private GameTestHelper test;
    private ServerLevel world;
    private ServerPlayer buyer;
    private String phase = "READY";
    private int ticks, observed, attempts, commits;
    private boolean recording;

    @Override public void onInitializeServer() {
        ServerLifecycleEvents.SERVER_STARTING.register(s -> s.setMotd("Appletrain reverse shop test"));
    }

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 18000)
    public void legacyServer(GameTestHelper helper) {
        test = helper;
        world = helper.getLevel();
        var server = world.getServer();
        try {
            require(SREConfig.instance().balanceProfile.name().equals("CLASSIC"), "CLASSIC required");
            var channels = ServerPlayNetworking.getGlobalReceivers();
            require(channels.containsAll(LEGACY) && BOUND.stream().noneMatch(channels::contains),
                    "Expected both legacy handlers and neither bound handler");
            var entries = ShopContent.getShopEntries(ModRoles.SINGER_ID);
            require(entries.size() == 5 && entries.stream().allMatch(e -> e.stack().is(ModItems.SINGER_MUSIC_DISC))
                    && entries.getFirst().price() == 100 && entries.getLast().price() == 500, "Wrong old catalog");
            server.getPlayerList().maxPlayers = 1;
            server.setUsesAuthentication(false);
            world.getGameRules().getRule(GameRules.RULE_FALL_DAMAGE).set(false, server);
            GameLifecycleEvents.ALLOW_GAME_END.register((level, winner, loose) -> level != world);
            ServerPlayNetworking.registerGlobalReceiver(Receipt.TYPE, (packet, context) -> {
                if (BUYER.equals(context.player().getGameProfile().getName())) receipts.add(packet);
            });
            EconomyEvents.BEFORE_SHOP_PURCHASE.register((context, current) -> {
                if (context.buyer() == buyer) attempts++;
                return current;
            });
            EconomyEvents.PURCHASE_COMMITTED.register((context, price) -> {
                if (context.buyer() == buyer) commits++;
            });
            recording = NetworkStatsCommand.started_record;
            NetworkStatsCommand.started_record = true;
            server.getConnection().startTcpServerListener(InetAddress.getByName("127.0.0.1"), port());
            note("CLASSIC old server, five singer discs, positions 0=100 and 4=500");
            marker("listening");
            test.runAfterDelay(1, this::tick);
        } catch (Exception | AssertionError | LinkageError error) {
            fail(error);
        }
    }

    private void start() {
        require(world.players().size() == 1, "Exactly one buyer required");
        buyer = world.players().getFirst();
        require(BUYER.equals(buyer.getGameProfile().getName()), "Unexpected player");
        var area = AreasWorldComponent.KEY.get(world);
        area.mapName = "reverse_probe";
        area.mapDisplayName = "Reverse probe";
        area.setRoomCount(1);
        area.setPlayArea(new AABB(-64, -64, -64, 64, 320, 64));
        for (int x = -2; x <= 2; x++) for (int z = -2; z <= 2; z++)
            world.setBlockAndUpdate(new BlockPos(x, 80, z), Blocks.STONE.defaultBlockState());
        buyer.setGameMode(GameType.ADVENTURE);
        buyer.teleportTo(0.5, 81, 0.5);
        buyer.fallDistance = 0;
        var mode = new SREMurderGameMode(SREGameModes.MURDER_ID, 12000, 1) {
            @Override public void beforeInitializeGame(ServerLevel level, SREGameWorldComponent game, List<ServerPlayer> players) {}
            @Override public void initializeGame(ServerLevel level, SREGameWorldComponent game, List<ServerPlayer> players) {
                game.addRole(buyer, ModRoles.SINGER, false);
            }
            @Override public void tickServerGameLoop(ServerLevel level, SREGameWorldComponent game) {}
        };
        GameUtils.setForcedReadyPlayers(List.of(buyer.getUUID()));
        GameUtils.trueStartGame(world, mode, 12000);
        GameUtils.initializeGame(world);
        SREGameWorldComponent.KEY.get(world).syncRoles();
        buyer.removeEffect(ModEffects.SAFE_TIME);
        buyer.getCooldowns().removeCooldown(ModItems.SINGER_MUSIC_DISC);
        SingerPlayerComponent.KEY.get(buyer).init();
        SREPlayerShopComponent.KEY.get(buyer).initializeBalance(2000);
    }

    private long packets(ResourceLocation id) {
        // The old receive mixin classifies a playing connection in the CLIENTBOUND bucket.
        // Receipt is C2S-only, Phase S2C-only. Count both buckets regardless of their labels.
        var stats = NetworkStatistics.getInstance();
        return stats.getServerPacketStats(id.toString()).count + stats.getClientPacketStats(id.toString()).count;
    }

    private void check(boolean report) {
        var game = SREGameWorldComponent.KEY.get(world);
        require(world.players().size() == 1 && world.players().contains(buyer)
                && game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE
                && game.getRole(buyer) == ModRoles.SINGER && !buyer.isSpectator() && buyer.isAlive(),
                "Buyer left the active round");
        var shop = SREPlayerShopComponent.KEY.get(buyer);
        int music = SingerPlayerComponent.KEY.get(buyer).musicType;
        require(shop.balance == 2000 && shop.getTotalCost() == 0 && music == -1 && attempts == 0 && commits == 0,
                "Unexpected purchase attempt, delivery or debit");
        if (!report) return;
        long sales = SRE.REPLAY_MANAGER.currentReplayData.getTimeline().stream()
                .filter(e -> e.getType() == GameReplayData.EventType.STORE_BUY && buyer.getUUID().equals(e.getSourcePlayer()))
                .count();
        long barriers = packets(Receipt.TYPE.id());
        long legacy = LEGACY.stream().mapToLong(this::packets).sum();
        long bound = BOUND.stream().mapToLong(this::packets).sum();
        note(phase + " receipts=" + barriers + " legacy=" + legacy + " bound=" + bound + " balance=" + shop.balance
                + " spent=" + shop.getTotalCost() + " attempts=" + attempts + " commits=" + commits
                + " music=" + music + " replaySales=" + sales);
        require(barriers == observed && legacy == 0 && bound == 0 && sales == 0, "Missing control or unexpected order");
    }

    private void tick() {
        try {
            Thread.sleep(50);
            require(++ticks < (phase.equals("READY") ? 7200 : 1800), "Timeout at " + phase);
            if (buyer != null) check(false);
            var receipt = receipts.poll();
            if (receipt != null) {
                require(phase.equals(receipt.step()), "Unexpected receipt " + receipt.step());
                observed++;
                if (phase.equals("READY")) start();
                check(true);
                switch (phase) {
                    case "READY" -> tell("CLASSIC");
                    case "CLASSIC" -> tell("TICKET");
                    case "TICKET" -> { phase = "SETTLE"; ticks = 0; }
                    case "ACK" -> {
                        NetworkStatsCommand.started_record = recording;
                        note("PASS four barriers, two clicks, no orders");
                        marker("passed");
                        test.succeed();
                        return;
                    }
                    default -> throw new IllegalStateException(phase);
                }
            }
            if (phase.equals("SETTLE") && ticks >= 20) {
                check(true);
                tell("DONE");
                phase = "ACK";
            }
            test.runAfterDelay(1, this::tick);
        } catch (Exception | AssertionError | LinkageError error) {
            fail(error);
        }
    }

    private void tell(String step) {
        phase = step;
        ticks = 0;
        ServerPlayNetworking.send(buyer, new Phase(step));
    }

    private void fail(Throwable error) {
        NetworkStatsCommand.started_record = recording;
        note("FAILED " + phase + " " + error);
        SRE.LOGGER.error("Reverse shop probe failed at {}", phase, error);
        if (buyer != null && ServerPlayNetworking.canSend(buyer, Phase.TYPE))
            ServerPlayNetworking.send(buyer, new Phase("FAILED"));
        test.fail("Reverse shop " + phase + " " + error);
    }
}
