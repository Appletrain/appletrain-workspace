package io.wifi.starrailexpress.game;

import com.habitrain.core.role.snapshot.RoleSnapshotManager;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.api.registry.RoleDiagnostics;
import io.wifi.starrailexpress.api.registry.RolePacks;
import net.minecraft.gametest.framework.GameTestHelper;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.storage.LevelResource;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/** Run only in the isolated 19-mod server. Exercise the actual Fabric pack stack and settlement boundary. */
final class RegistryReloadProbe {
    private RegistryReloadProbe() {}

    static void verify(GameTestHelper helper) {
        var baseline = RoleCatalogAudit.capture();
        RoleCatalogAudit.save(baseline);
        var server = helper.getLevel().getServer();
        var repository = server.getPackRepository();
        var original = List.copyOf(repository.getSelectedIds());
        var snapshots = RoleSnapshotManager.INSTANCE;
        var before = RolePacks.diagnostics();
        String originalHash = RoleDiagnostics.snapshotHash();
        var guard = ResourceLocation.parse("noellesroles:guard");
        var sibling = ResourceLocation.parse("noellesroles:thief");
        var broken = ResourceLocation.parse("test_probe:broken");
        var healthy = ResourceLocation.parse("test_probe:healthy");
        var first = TMMRoles.getRole(guard);
        helper.assertTrue(first != null && before.values().stream().noneMatch(row -> row.status().equals("INVALID")),
                "Unhealthy startup catalog");
        var base = server.getWorldPath(LevelResource.DATAPACK_DIR);
        try {
            Files.createDirectories(base);
            var pack = Files.createTempDirectory(base, "sre_reload_");
            try {
                Files.writeString(pack.resolve("pack.mcmeta"),
                        "{\"pack\":{\"pack_format\":48,\"description\":\"Role reload test\"}}");
                var roles = Files.createDirectories(pack.resolve("data/test_probe/sre_roles"));
                var changes = Files.createDirectories(pack.resolve("data/noellesroles/sre_roles"));
                Files.writeString(roles.resolve("broken.json"), """
                        {"faction":"starrailexpress:civilian",
                         "skills":[{"slot":"primary_g","handler":"test_probe:missing"}]}
                        """);
                Files.writeString(roles.resolve("healthy.json"), """
                        {"faction":"starrailexpress:civilian","legacy_aliases":["test_probe:old"]}
                        """);
                Files.writeString(changes.resolve("guard.json"), "{\"load_mode\":\"disabled\"}");
                Files.writeString(changes.resolve("thief.json"), """
                        {"load_mode":"merge","spawn":{"weight":23},"components":{"starrailexpress:shop_catalog":null}}
                        """);
                repository.reload();
                var selected = new ArrayList<>(original);
                selected.add("file/" + pack.getFileName());
                snapshots.beginRound();
                reload(server, selected);
                helper.assertTrue(RolePacks.diagnostics() == before && TMMRoles.getRole(guard) == first,
                        "A running round observed a pending role");
                helper.assertTrue(originalHash.equals(RoleDiagnostics.snapshotHash()), "Pending data changed the active digest");
                snapshots.endRound();
                RolePacks.promote();
                helper.assertTrue(RolePacks.diagnostics() == before, "Settlement observed a pending role");
                snapshots.activatePending();
                var failure = RolePacks.diagnostics().get(broken);
                helper.assertTrue(failure != null && failure.status().equals("INVALID")
                                && failure.errorDetail().contains("skills[0].handler"),
                        "Invalid handler was not isolated at the field");
                helper.assertTrue(TMMRoles.getRole(healthy) != null && TMMRoles.getRole(broken) == null
                                && TMMRoles.getRole(ResourceLocation.parse("test_probe:old")) == TMMRoles.getRole(healthy),
                        "Healthy sibling or alias was lost");
                helper.assertTrue(TMMRoles.getRole(guard) == null && RolePacks.spawn(sibling).weight() == 23
                                && ShopContent.getShopEntries(sibling).isEmpty(),
                        "Disable, merge or component deletion was lost");
                var commands = server.getCommands();
                var source = server.createCommandSourceStack();
                commands.performPrefixedCommand(source, "sre role inspect test_probe:broken");
                commands.performPrefixedCommand(source, "sre role list --status INVALID");
                var dispatcher = commands.getDispatcher();
                helper.assertTrue(dispatcher.execute(
                        "sre role list --faction starrailexpress:civilian --mod test_probe --status ACTIVE", source) == 1
                        && dispatcher.execute(
                        "sre role list --status ACTIVE --mod test_probe --faction starrailexpress:killer", source) == 0,
                        "Role diagnostics did not intersect the requested filters");
            } finally {
                if (snapshots.round() != null) snapshots.endRound();
                snapshots.activatePending();
                reload(server, original);
                try (var paths = Files.walk(pack)) {
                    for (Path file : paths.sorted(Comparator.reverseOrder()).toList()) Files.delete(file);
                }
                repository.reload();
            }
        } catch (com.mojang.brigadier.exceptions.CommandSyntaxException error) {
            throw new AssertionError("Role diagnostics syntax", error);
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
        helper.assertTrue(TMMRoles.getRole(guard) == first && RolePacks.diagnostics().keySet().equals(before.keySet()),
                "Restoring the original packs left stale IDs");
        helper.assertTrue(originalHash.equals(RoleDiagnostics.snapshotHash()), "Restoring packs changed the active digest");
        helper.assertTrue(baseline.equals(RoleCatalogAudit.capture()), "Restoring packs changed effective role fields");
        server.getCommands().performPrefixedCommand(server.createCommandSourceStack(), "sre role dump");
        SRE.LOGGER.info("[acceptance] role registry round, settlement, invalid entry and restore passed");
    }

    private static void reload(MinecraftServer server, List<String> selected) {
        var load = server.reloadResources(selected);
        server.managedBlock(load::isDone);
        load.join();
    }
}
