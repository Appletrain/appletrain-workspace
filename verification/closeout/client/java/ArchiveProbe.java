package com.habitrain.core.client.gui;

import io.qihai.QihaiFeatureFlags;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.TMMRoles;
import net.minecraft.client.Minecraft;
import net.minecraft.resources.ResourceLocation;
import org.agmas.noellesroles.client.screen.RoleIntroScreenRegistry;

public final class ArchiveProbe {
    public static void verify(Minecraft client) {
        var catalog = new RoleArchiveCatalog();
        var original = System.getProperty("qihai.experimental");
        try {
            for (boolean enabled : new boolean[]{false, true}) {
                System.setProperty("qihai.experimental", Boolean.toString(enabled));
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
            if (original == null) System.clearProperty("qihai.experimental");
            else System.setProperty("qihai.experimental", original);
        }
        SRE.LOGGER.info("[acceptance] Qihai archive and admin filters passed");
    }
}
