package test.views;

import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.RoleVisibilityService;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.cca.AreasWorldComponent;
import io.wifi.starrailexpress.cca.SREGameWorldComponent;
import io.wifi.starrailexpress.cca.SRERoleWorldComponent;
import io.wifi.starrailexpress.game.GameUtils;
import io.wifi.starrailexpress.game.modes.SREMurderGameMode;
import net.fabricmc.fabric.api.gametest.v1.FabricGameTest;
import net.fabricmc.api.DedicatedServerModInitializer;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.minecraft.core.BlockPos;
import net.minecraft.gametest.framework.GameTest;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.GameRules;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.phys.AABB;
import org.agmas.noellesroles.role.ModRoles;

import java.io.IOException;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.UUID;

/** Test JVM only. Each message follows the actual CCA packets and carries no expected role. */
public final class ViewServer implements FabricGameTest, DedicatedServerModInitializer {
    private GameTestHelper test;
    private ServerLevel world;
    private int stage;
    private long expiry;
    private UUID viewerId;
    private int oldEntity;

    @Override public void onInitializeServer() {
        ServerLifecycleEvents.SERVER_STARTING.register(server -> server.setMotd("Appletrain role view check"));
    }

    @GameTest(template = EMPTY_STRUCTURE, timeoutTicks = 10000)
    public void checkViews(GameTestHelper test) throws IOException {
        this.test = test;
        world = test.getLevel();
        var server = world.getServer();
        server.getPlayerList().maxPlayers = 2;
        world.getGameRules().getRule(GameRules.RULE_FALL_DAMAGE).set(false, server);
        server.setUsesAuthentication(false);
        server.getConnection().startTcpServerListener(InetAddress.getByName("127.0.0.1"), Integer.getInteger("pair.port"));
        Files.writeString(Path.of("listening"), "ok");
        test.runAfterDelay(1, this::tick);
    }

    private void tick() {
        try {
            Thread.sleep(50);
            if (!advance()) test.runAfterDelay(1, this::tick);
        } catch (Exception error) {
            SRE.LOGGER.error("View check failed at {}", stage, error);
            throw new IllegalStateException("View check failed at " + stage, error);
        }
    }

    private boolean advance() throws IOException {
        if (!Files.exists(Path.of("../pair_one/ack-" + stage))
                || !Files.exists(Path.of("../pair_two/ack-" + stage))) return false;
        var a = world.getServer().getPlayerList().getPlayerByName("SreFirst");
        var b = world.getServer().getPlayerList().getPlayerByName("SreSecond");
        if (a == null || b == null) return false;
        var game = SREGameWorldComponent.KEY.get(world);
        var service = RoleVisibilityService.get(world);
        switch (stage) {
            case 0 -> {
                var area = AreasWorldComponent.KEY.get(world);
                area.mapName = "view_probe";
                area.mapDisplayName = "View probe";
                area.setRoomCount(2);
                area.setPlayArea(new AABB(-64, -64, -64, 64, 320, 64));
                for (int x = -4; x <= 4; x++) for (int z = -4; z <= 4; z++) {
                    world.setBlockAndUpdate(new BlockPos(x, 80, z), Blocks.STONE.defaultBlockState());
                }
                for (var player : List.of(a, b)) {
                    player.setGameMode(GameType.ADVENTURE);
                    player.teleportTo(player == a ? 0.5 : 2.5, 81, 0.5);
                    player.fallDistance = 0;
                }
                var mode = new SREMurderGameMode(SRE.id("view_probe"), 12000, 2) {
                    @Override public void beforeInitializeGame(ServerLevel l, SREGameWorldComponent g, List<ServerPlayer> p) {}
                    @Override public void initializeGame(ServerLevel l, SREGameWorldComponent g, List<ServerPlayer> p) {
                        g.addRole(a, TMMRoles.CIVILIAN, false);
                        g.addRole(b, ModRoles.MERCENARY);
                    }
                    @Override public void tickServerGameLoop(ServerLevel l, SREGameWorldComponent g) {}
                };
                GameUtils.setForcedReadyPlayers(List.of(a.getUUID(), b.getUUID()));
                GameUtils.trueStartGame(world, mode, 12000);
                GameUtils.initializeGame(world);
                test.assertTrue(game.getGameStatus() == SREGameWorldComponent.GameStatus.ACTIVE, "Not playing");
                SRERoleWorldComponent.KEY.get(world).sync();
            }
            case 1 -> {
                test.assertTrue(service.grant(b, a, 40), "Grant denied");
                expiry = world.getGameTime() + 40;
            }
            case 2 -> {
                if (world.getGameTime() < expiry) return false;
                service.tick();
            }
            case 3 -> test.assertTrue(service.grant(a, b, 200), "Reverse grant denied");
            case 4 -> {
                game.addRole(a, TMMRoles.KILLER, false);
                game.addRole(b, ModRoles.JESTER);
                service.tick();
            }
            case 5 -> {
                game.addRole(a, TMMRoles.CIVILIAN, false);
                game.addRole(b, ModRoles.MERCENARY);
                b.setGameMode(GameType.SPECTATOR);
                service.tick();
            }
            case 6 -> {
                b.setGameMode(GameType.ADVENTURE);
                service.tick();
            }
            case 7 -> {
                test.assertTrue(service.grant(b, a, 1000), "Reconnect grant denied");
                viewerId = b.getUUID();
                oldEntity = b.getId();
            }
            case 8 -> {
                if (oldEntity == b.getId() || !Files.exists(Path.of("../pair_two/rejoined"))) return false;
                test.assertTrue(b.getUUID().equals(viewerId), "Identity changed");
                b.setGameMode(GameType.ADVENTURE);
                service.tick();
                SRERoleWorldComponent.KEY.get(world).syncWith(b);
            }
            case 9 -> {
                GameUtils.finalizeGame(world);
                Files.writeString(Path.of("passed"), "ok");
                test.succeed();
                return true;
            }
            default -> throw new AssertionError("Invalid stage");
        }
        stage++;
        a.sendSystemMessage(Component.literal("view-check/" + stage + "/" + b.getUUID()));
        b.sendSystemMessage(Component.literal("view-check/" + stage + "/" + a.getUUID()));
        return false;
    }
}
