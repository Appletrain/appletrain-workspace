package io.wifi.starrailexpress.api.registry;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonElement;
import com.mojang.serialization.Codec;
import com.mojang.serialization.DataResult;
import com.mojang.serialization.JsonOps;
import net.fabricmc.fabric.api.resource.IdentifiableResourceReloadListener;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.packs.resources.ResourceManager;
import net.minecraft.server.packs.resources.SimpleJsonResourceReloadListener;
import net.minecraft.util.profiling.ProfilerFiller;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.function.BiConsumer;

/**
 * Minecraft 1.21.1 SERVER_DATA reload listener scanning data/<namespace>/sre_roles/<path>.json.
 *
 * Important 1.21.1 note: SimpleJsonResourceReloadListener takes (Gson, String) in 1.21.1.
 * Codec validation runs inside apply() with per-role fault isolation so one malformed JSON
 * records an INVALID diagnostic entry without rolling back healthy roles in the same mod/pack.
 */
public final class RoleDataPackReloadListener<D>
        extends SimpleJsonResourceReloadListener
        implements IdentifiableResourceReloadListener {

    private static final Gson GSON = new GsonBuilder().disableHtmlEscaping().create();
    public static final String DIRECTORY = "sre_roles";
    private static final ResourceLocation LISTENER_ID =
        ResourceLocation.fromNamespaceAndPath("starrailexpress", "role_data_loader");

    private final Codec<D> definitionCodec;
    private final BiConsumer<Map<ResourceLocation, D>, Map<ResourceLocation, String>> snapshotConsumer;

    public RoleDataPackReloadListener(
            Codec<D> definitionCodec,
            BiConsumer<Map<ResourceLocation, D>, Map<ResourceLocation, String>> snapshotConsumer
    ) {
        super(GSON, DIRECTORY);
        this.definitionCodec = definitionCodec;
        this.snapshotConsumer = snapshotConsumer;
    }

    @Override
    public ResourceLocation getFabricId() {
        return LISTENER_ID;
    }

    @Override
    protected void apply(
            Map<ResourceLocation, JsonElement> rawEntries,
            ResourceManager resourceManager,
            ProfilerFiller profiler
    ) {
        Map<ResourceLocation, D> validDefinitions = new LinkedHashMap<>();
        Map<ResourceLocation, String> invalidDiagnostics = new LinkedHashMap<>();

        for (Map.Entry<ResourceLocation, JsonElement> entry : rawEntries.entrySet()) {
            ResourceLocation roleId = entry.getKey();
            DataResult<D> parsed = definitionCodec.parse(JsonOps.INSTANCE, entry.getValue());

            parsed.resultOrPartial(err -> invalidDiagnostics.put(roleId, err))
                  .ifPresent(def -> validDefinitions.put(roleId, def));
        }

        // Feeds L2 Snapshot State Machine: commits immediately if in LOBBY,
        // or stages into PENDING snapshot if a ROUND is currently active,
        // while always recording invalidDiagnostics into RoleDiagnostics.
        snapshotConsumer.accept(Map.copyOf(validDefinitions), Map.copyOf(invalidDiagnostics));
    }
}
