package io.wifi.starrailexpress.game;

import com.habitrain.core.api.role.v3.RoleKey;
import com.habitrain.core.role.config.RoleConfigApplyService;
import com.habitrain.core.role.config.RoleExtensionConfigService;
import com.habitrain.core.role.config.RoleManifestService;
import com.habitrain.core.role.config.RoleSnapshotService;
import com.habitrain.core.role.snapshot.RoleSnapshotArchive;
import com.habitrain.core.role.snapshot.RoleSnapshotManager;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.SRERole;
import io.wifi.starrailexpress.api.registry.RolePacks;
import io.wifi.starrailexpress.api.registry.RolePackView;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.storage.LevelResource;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/** Exercise the real reload listener, a synchronous config edit, a failed setter and a clean retry. */
final class CatalogCommitProbe {
    static void verify(GameTestHelper helper, SRERole role) {
        var server = helper.getLevel().getServer();
        var repository = server.getPackRepository();
        var selected = List.copyOf(repository.getSelectedIds());
        var snapshots = RoleSnapshotManager.INSTANCE;
        var config = RoleExtensionConfigService.INSTANCE;
        boolean originalHooks = config.isAllowGlobalHooks();
        var key = RoleKey.of(role.identifier());
        var old = snapshots.current();
        var previous = old.find(key).orElseThrow().profile();
        var revision = RolePacks.revision();
        var originalView = RolePackView.current();
        var originalDefaults = originalView.defaults(role);
        var entries = RolePacks.diagnostics();
        int maxSpawn = role.spawnInfo.maxSpawn, minSpawn = role.spawnInfo.minEnabledPlayer;
        try {
            var dir = Files.createDirectories(server.getWorldPath(LevelResource.DATAPACK_DIR));
            var pack = Files.createTempDirectory(dir, "sre_commit_");
            try {
                Files.writeString(pack.resolve("pack.mcmeta"), """
                        {"pack":{"pack_format":48,"description":"Catalog transaction test"}}
                        """);
                var changes = Files.createDirectories(pack.resolve("data/appletrain_core_acceptance/sre_roles"));
                Files.writeString(changes.resolve("later.json"), """
                        {"load_mode":"merge","faction":"starrailexpress:killer",
                         "spawn":{"max_count":2,"min_players":9}}
                        """);
                repository.reload();
                var withTest = new ArrayList<>(selected);
                withTest.add("file/" + pack.getFileName());
                snapshots.beginRound();
                var manifest = RoleManifestService.build();
                var gameplay = RoleSnapshotService.build();
                config.setAllowGlobalHooks(!originalHooks);
                RoleConfigApplyService.applyAndBroadcast(server);
                reload(server, withTest);
                snapshots.activatePending();
                var queued = snapshots.pending();
                helper.assertTrue(queued != null && RolePacks.hasPending() && snapshots.current() == old
                        && RolePacks.diagnostics() == entries && role.isInnocent() && role.defaultMaxCount == 0
                        && manifest.equals(RoleManifestService.build()), "Round observed a partial update");
                snapshots.endRound();
                RolePacks.promote();
                helper.assertTrue(snapshots.lastEnded() == old && RolePacks.revision() == revision
                        && manifest.equals(RoleManifestService.build()), "Settlement changed the manifest");
                var archive = RoleSnapshotArchive.INSTANCE.all();
                RegistrationProbe.failActivation = true;
                snapshots.scheduleActivatePendingNextTick();
                boolean committed = snapshots.tickActivatePendingIfDue();
                var reconnect = RoleSnapshotService.build();
                helper.assertTrue(!RegistrationProbe.failActivation && !committed && RolePacks.hasPending()
                        && snapshots.current() == old && snapshots.pending() == queued
                        && snapshots.catalogRevision() == revision && RolePacks.revision() == revision
                        && RolePacks.diagnostics() == entries && RoleSnapshotArchive.INSTANCE.all().equals(archive)
                        && role.defaultMaxCount == previous.defaultMax() && role.isInnocent()
                        && role.defaultEnableNeedPlayerCount == previous.needPlayerCount()
                        && role.spawnInfo.maxSpawn == maxSpawn && role.spawnInfo.minEnabledPlayer == minSpawn
                        && manifest.equals(RoleManifestService.build())
                        && reconnect.gameplayEntryIds().equals(gameplay.gameplayEntryIds())
                        && reconnect.gameplayProviderIds().equals(gameplay.gameplayProviderIds()),
                        "Failed catalog leaked into the lobby, archive, reconnect or native role");
                snapshots.activatePending();
                var current = snapshots.current();
                var updatedView = RolePackView.current();
                helper.assertTrue(originalView.revision() == revision && updatedView.revision() == revision + 1
                        && originalDefaults != null && originalDefaults.equals(originalView.defaults(role))
                        && updatedView.defaults(role).minPlayers() == 9,
                        "A new pack revision leaked into an earlier view");
                var profile = current.find(key).orElseThrow().profile();
                var now = RoleManifestService.build();
                helper.assertTrue(!RolePacks.hasPending() && snapshots.pending() == null
                        && current != old && current != queued && snapshots.catalogRevision() == revision + 1
                        && RolePacks.revision() == revision + 1 && profile.defaultMax() == 2
                        && profile.needPlayerCount() == 9 && !profile.innocent() && profile.canUseKiller()
                        && role.defaultMaxCount == 2 && role.defaultEnableNeedPlayerCount == 9
                        && role.isKillerTeam() && now.configJson().equals(config.toJsonString())
                        && !now.configJson().equals(manifest.configJson())
                        && now.lobbySnapshotId().equals(current.id().toString())
                        && RoleSnapshotService.build().lobbySnapshotId().equals(now.lobbySnapshotId()),
                        "Combined pack and config update did not commit together");
            } finally {
                RegistrationProbe.failActivation = false;
                if (snapshots.round() != null) snapshots.endRound();
                snapshots.activatePending();
                config.setAllowGlobalHooks(originalHooks);
                reload(server, selected);
                try (var paths = Files.walk(pack)) {
                    for (var path : paths.sorted(Comparator.reverseOrder()).toList()) Files.delete(path);
                }
                repository.reload();
            }
        } catch (IOException failure) {
            throw new UncheckedIOException(failure);
        }
        helper.assertTrue(role.isInnocent() && role.defaultMaxCount == previous.defaultMax()
                && snapshots.current().find(key).orElseThrow().profile().equals(previous),
                "Restored pack retained fields from the failed or promoted candidate");
        SRE.LOGGER.info("[acceptance] combined catalog rollback, retry and reconnect passed");
    }

    private static void reload(MinecraftServer server, List<String> selected) {
        var load = server.reloadResources(selected);
        server.managedBlock(load::isDone);
        load.join();
    }
}
