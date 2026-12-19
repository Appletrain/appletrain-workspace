package io.wifi.starrailexpress.game;

import com.habitrain.core.game.sre.role.SreRolePoolFilter;
import com.habitrain.core.role.snapshot.RoleSnapshotManager;
import io.wifi.starrailexpress.SRE;
import io.wifi.starrailexpress.api.RoleSkill;
import io.wifi.starrailexpress.api.TMMRoles;
import io.wifi.starrailexpress.api.registry.RolePacks;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeMap;

/** Stable, diffable shadow comparison. Profile fields and actual server object fields stay separate. */
final class RoleCatalogAudit {
    static List<String> capture() {
        var snapshot = java.util.Objects.requireNonNull(RoleSnapshotManager.INSTANCE.current());
        var rows = new TreeMap<String, String>();
        var differences = new ArrayList<String>();
        for (var entry : snapshot.effectiveRoles()) {
            var role = entry.role();
            var profile = entry.profile();
            var id = entry.key().location();
            var frozen = List.of(profile.innocent(), profile.canUseKiller(), profile.vigilanteTeam(),
                    profile.neutral(), profile.neutralForKiller(), profile.neutralForInnocent(),
                    profile.defaultMax(), profile.needPlayerCount(), profile.enableChance(), profile.maxPlayerCount());
            var live = List.of(role.isInnocent(), role.canUseKiller(), role.isVigilanteTeam(),
                    role.isNeutrals(), role.isNeutralForKiller(), role.isNeutralForInnocent(),
                    role.defaultMaxCount, role.defaultEnableNeedPlayerCount, role.defaultEnableChance,
                    role.defaultEnableMaxPlayerCount);
            if (!frozen.equals(live)) differences.add(id.toString());
            var skills = RoleSkill.getDefinitions(role).stream().map(s ->
                    s.id() + "/" + s.cooldownTicks() + "/" + s.maxCharges()).toList();
            rows.put(id.toString(), String.join("\t", id.toString(), frozen.toString(), live.toString(),
                    String.valueOf(role.spawnInfo.maxSpawn), String.valueOf(role.spawnInfo.minEnabledPlayer),
                    String.valueOf(role.getInitialCoinCount()), String.valueOf(SreRolePoolFilter.isCurrentModeRandomizable(role)),
                    String.valueOf(TMMRoles.getRole(id) == role), skills.toString(), String.valueOf(RolePacks.spawn(id))));
        }
        SRE.LOGGER.info("[acceptance] shadow roles={} differences={} ids={}", rows.size(), differences.size(), differences);
        return List.copyOf(rows.values());
    }

    static void save(List<String> rows) {
        try {
            Path reports = Files.createDirectories(Path.of("reports"));
            Files.write(reports.resolve("role-fields.tsv"), rows);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
