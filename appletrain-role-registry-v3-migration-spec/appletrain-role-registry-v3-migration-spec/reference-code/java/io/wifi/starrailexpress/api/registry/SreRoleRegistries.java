package io.wifi.starrailexpress.api.registry;

import net.fabricmc.fabric.api.event.registry.FabricRegistryBuilder;
import net.fabricmc.fabric.api.event.registry.RegistryAttribute;
import net.fabricmc.loader.api.EntrypointContainer;
import net.fabricmc.loader.api.FabricLoader;
import net.fabricmc.loader.api.metadata.ModMetadata;
import net.minecraft.core.Registry;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;

import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * L1 Static Synced Registries for Role Capabilities, Skill Handlers, and Win Predicates.
 * Target: Minecraft 1.21.1 (Mojang Official Mappings, Java 21, Fabric API).
 * Headless-safe: zero client class references in <clinit>.
 */
public final class SreRoleRegistries {
    public static final String NAMESPACE = "starrailexpress";
    public static final String BOOTSTRAP_ENTRYPOINT_KEY = "sre:role_bootstrap";

    public static final ResourceKey<Registry<DataComponentType<?>>> ROLE_COMPONENT_TYPE_KEY =
        ResourceKey.createRegistryKey(id("role_component_type"));

    public static final ResourceKey<Registry<RoleSkillHandler>> ROLE_SKILL_HANDLER_KEY =
        ResourceKey.createRegistryKey(id("role_skill_handler"));

    public static final ResourceKey<Registry<RoleWinPredicate>> WIN_PREDICATE_KEY =
        ResourceKey.createRegistryKey(id("win_predicate"));

    public static final Registry<DataComponentType<?>> ROLE_COMPONENT_TYPE =
        FabricRegistryBuilder.createSimple(ROLE_COMPONENT_TYPE_KEY)
            .attribute(RegistryAttribute.SYNCED)
            .buildAndRegister();

    public static final Registry<RoleSkillHandler> ROLE_SKILL_HANDLER =
        FabricRegistryBuilder.createSimple(ROLE_SKILL_HANDLER_KEY)
            .attribute(RegistryAttribute.SYNCED)
            .buildAndRegister();

    public static final Registry<RoleWinPredicate> WIN_PREDICATE =
        FabricRegistryBuilder.createSimple(WIN_PREDICATE_KEY)
            .attribute(RegistryAttribute.SYNCED)
            .buildAndRegister();

    private static final Map<ResourceLocation, HandlerProvenance> PROVENANCE_BY_ID = new ConcurrentHashMap<>();

    private SreRoleRegistries() {}

    public static ResourceLocation id(String path) {
        return ResourceLocation.fromNamespaceAndPath(NAMESPACE, path);
    }

    /**
     * Invoked deterministically once during L1 ModInitializer#onInitialize before registries freeze.
     */
    public static void bootstrapAllProviders() {
        List<EntrypointContainer<RoleBootstrap>> containers =
            FabricLoader.getInstance().getEntrypointContainers(BOOTSTRAP_ENTRYPOINT_KEY, RoleBootstrap.class);

        for (EntrypointContainer<RoleBootstrap> container : containers) {
            ModMetadata meta = container.getProvider().getMetadata();
            RoleBootstrap entrypoint = container.getEntrypoint();
            String entrypointClass = entrypoint.getClass().getName();

            RoleBootstrap.Context ctx = new RoleBootstrap.Context() {
                @Override
                public <T> DataComponentType<T> registerComponentType(ResourceLocation id, DataComponentType<T> type) {
                    Registry.register(ROLE_COMPONENT_TYPE, id, type);
                    recordProvenance(id, meta, entrypointClass);
                    return type;
                }

                @Override
                public RoleSkillHandler registerSkillHandler(ResourceLocation id, RoleSkillHandler handler) {
                    Registry.register(ROLE_SKILL_HANDLER, id, handler);
                    recordProvenance(id, meta, entrypointClass);
                    return handler;
                }

                @Override
                public RoleWinPredicate registerWinPredicate(ResourceLocation id, RoleWinPredicate predicate) {
                    Registry.register(WIN_PREDICATE, id, predicate);
                    recordProvenance(id, meta, entrypointClass);
                    return predicate;
                }
            };

            entrypoint.register(ctx);
        }
    }

    private static void recordProvenance(ResourceLocation id, ModMetadata meta, String entrypointClass) {
        PROVENANCE_BY_ID.put(id, new HandlerProvenance(
            meta.getId(),
            meta.getVersion().getFriendlyString(),
            entrypointClass
        ));
    }

    public static HandlerProvenance provenanceOf(ResourceLocation id) {
        return PROVENANCE_BY_ID.get(id);
    }

    public record HandlerProvenance(String modId, String modVersion, String entrypointClass) {}

    @FunctionalInterface
    public interface RoleSkillHandler {
        void execute(RoleActionContext context);
    }

    @FunctionalInterface
    public interface RoleWinPredicate {
        boolean testWin(RoleActionContext context);
    }
}
