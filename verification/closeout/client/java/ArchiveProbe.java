package com.habitrain.core.client.gui;

import io.qihai.QihaiFeatureFlags;
import io.qihai.client.admin.AdminPanelAuthClient;
import io.qihai.client.screen.AdminPanelScreen;
import java.util.List;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.TMMRoles;
import net.minecraft.client.Minecraft;
import net.minecraft.resources.ResourceLocation;
import org.agmas.noellesroles.client.screen.RoleIntroScreenRegistry;

public final class ArchiveProbe {
    public static void verify(Minecraft client) throws ReflectiveOperationException {
        var catalog = new RoleArchiveCatalog();
        var original = System.getProperty("qihai.experimental");
        boolean authorized = AdminPanelAuthClient.isSelfAuthorized();
        boolean superAdmin = AdminPanelAuthClient.isSelfSuperAdmin();
        var panel = new AdminPanelScreen();
        client.setScreen(panel);
        var rows = AdminPanelScreen.class.getDeclaredField("roleRows");
        var selection = AdminPanelScreen.class.getDeclaredField("selectedRoleId");
        rows.setAccessible(true);
        selection.setAccessible(true);
        try {
            for (boolean enabled : new boolean[]{false, true}) {
                System.setProperty("qihai.experimental", Boolean.toString(enabled));
                AdminPanelAuthClient.applySync(true, false, false, List.of(), List.of());
                panel.onAuthSynced();
                int adminCount = ((List<?>) rows.get(panel)).size();
                selection.set(panel, ResourceLocation.parse("qihai:goc_agent"));
                AdminPanelAuthClient.applySync(false, false, false, List.of(), List.of());
                panel.onAuthSynced();
                int removed = adminCount - ((List<?>) rows.get(panel)).size();
                if (removed != (QihaiFeatureFlags.isExperimentalEnabled() ? 2 : 0) || selection.get(panel) != null) {
                    throw new AssertionError("Stale role selection after permission loss");
                }
                for (String path : new String[]{"goc_agent", "eleven_merchant"}) {
                    var id = ResourceLocation.fromNamespaceAndPath("qihai", path);
                    var role = TMMRoles.ROLES.get(id);
                    if (role == null) throw new AssertionError("Unregistered " + id);
                    catalog.resetAllFilters();
                    catalog.reloadAvailableRoles();
                    catalog.setPinnedVisibleRole(role);
                    catalog.refresh(client);
                    if (catalog.filteredEntries().isEmpty() || catalog.filteredEntries().contains(role)
                            || catalog.normalizeEntry(role) != null) throw new AssertionError("Pinned " + id);
                    catalog.setSearchQuery(id.toString());
                    catalog.refresh(client);
                    if (catalog.totalVisibleInAllCategories() != 0 || !catalog.filteredEntries().isEmpty()
                            || RoleArchiveCatalog.CATEGORIES.stream().anyMatch(c -> catalog.countForCategory(c) != 0)) {
                        throw new AssertionError("Search leak " + id);
                    }
                    var screen = new AppleRoleArchiveScreen(new RoleIntroScreenRegistry.Request(
                            null, client.player, role, null, true));
                    if (screen.selectedEntryForTest() == role) throw new AssertionError("Direct open " + id);
                    if (!QihaiFeatureFlags.hideInCatalog(id, false)
                            || QihaiFeatureFlags.hideInCatalog(id, true) == QihaiFeatureFlags.isExperimentalEnabled()) {
                        throw new AssertionError("Admin catalog " + id);
                    }
                }
            }
        } finally {
            AdminPanelAuthClient.applySync(authorized, superAdmin, false, List.of(), List.of());
            client.setScreen(null);
            if (original == null) System.clearProperty("qihai.experimental");
            else System.setProperty("qihai.experimental", original);
        }
        SRE.LOGGER.info("[acceptance] Qihai archive and admin filters passed");
    }
}
