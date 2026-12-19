package appletrain.verification.roles;

import com.google.gson.Gson;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.stream.JsonReader;
import com.google.gson.stream.JsonToken;
import com.mojang.serialization.Codec;
import com.mojang.serialization.JsonOps;
import com.habitrain.core.api.role.v3.RoleQuery;
import com.habitrain.core.api.role.v3.definition.RoleCompatibilityProfile;
import io.wifi.starrailexpress.api.SRERole.SpecialMapRoleMap;
import net.minecraft.resources.ResourceLocation;
import org.junit.jupiter.api.Test;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.Handle;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.InvokeDynamicInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.TreeSet;
import java.util.regex.Pattern;

import static org.junit.jupiter.api.Assertions.*;

/** Runs on named production bytecode and source resources, without launching a game. */
final class ProductionBoundaryTest {
    private static final Path RESOURCES = Path.of(System.getProperty("role.resources"));
    private static final Pattern ROLE = Pattern.compile("(?:.*/)?(data|assets)/([^/]+)/sre_roles/(.+)\\.json");
    private static final String MIXIN = "Lorg/spongepowered/asm/mixin/Mixin;";

    // Compiled against the addon's public classifiers, without the full SRE dev jar.
    @Test void mapFiltersAreUsableThroughThePublicRoleApi() {
        var profile = RoleCompatibilityProfile.builder().specialMapRole(SpecialMapRoleMap.HORSE).build();
        var query = RoleQuery.builder().mapAbilities(profile.specialMapRole()).build();
        assertEquals(Set.of(SpecialMapRoleMap.HORSE), query.mapAbilities());
    }

    @Test void productionUsesOnlyTheRoleBootstrap() throws IOException {
        var metadata = read(RESOURCES.resolve("fabric.mod.json"));
        var entries = metadata.getAsJsonObject("entrypoints");
        assertFalse(metadata.has("mixins"), "Remove downstream Mixin configurations");
        assertFalse(entries.has("habitrain:role_extensions"));
        assertFalse(entries.has("habitrain:role_client_extensions"));
        if (metadata.has("custom") && metadata.getAsJsonObject("custom").has("habitrain_core:role_api")) {
            assertEquals("3.0", metadata.getAsJsonObject("custom").get("habitrain_core:role_api").getAsString());
        }
        var bootstraps = entries.getAsJsonArray("sre:role_bootstrap");
        assertNotNull(bootstraps);
        assertFalse(bootstraps.isEmpty());
        var classes = new HashSet<String>();
        for (String root : System.getProperty("role.classes").split(Pattern.quote(File.pathSeparator))) {
            if (!Files.isDirectory(Path.of(root))) continue;
            try (var files = Files.walk(Path.of(root))) {
                for (var file : files.filter(f -> f.toString().endsWith(".class")).toList()) {
                    var node = new ClassNode();
                    new ClassReader(Files.readAllBytes(file)).accept(node, ClassReader.SKIP_DEBUG | ClassReader.SKIP_FRAMES);
                    classes.add(node.name.replace('/', '.'));
                    if (node.visibleAnnotations != null)
                        assertFalse(node.visibleAnnotations.stream().anyMatch(a -> MIXIN.equals(a.desc)), node.name);
                    if (node.invisibleAnnotations != null)
                        assertFalse(node.invisibleAnnotations.stream().anyMatch(a -> MIXIN.equals(a.desc)), node.name);
                    for (var method : node.methods) for (var insn : method.instructions) {
                        if (insn instanceof MethodInsnNode call) checkCall(node.name, call.owner, call.name);
                        if (insn instanceof InvokeDynamicInsnNode dynamic) for (var arg : dynamic.bsmArgs)
                            if (arg instanceof Handle h) checkCall(node.name, h.getOwner(), h.getName());
                    }
                }
            }
        }
        for (String key : Set.of("sre:role_bootstrap", "sre:role_client_bootstrap")) {
            if (!entries.has(key)) continue;
            for (JsonElement provider : entries.getAsJsonArray(key)) {
                String value = provider.isJsonObject() ? provider.getAsJsonObject().get("value").getAsString()
                        : provider.getAsString();
                assertTrue(classes.contains(value.split("::", 2)[0]), "Missing entrypoint " + value);
            }
        }
    }

    private static void checkCall(String caller, String owner, String name) {
        boolean direct = (owner.endsWith("/TMMRoles") && Set.of("registerRole", "registerBuiltin", "register").contains(name))
                || (owner.startsWith("com/habitrain/core/api/role/") && !owner.startsWith("com/habitrain/core/api/role/v3/"))
                || (owner.endsWith("/SRERole") && name.equals("registerAs"))
                || (owner.endsWith("/RoleSkill") && name.equals("registerLegacy"))
                || (owner.endsWith("/RoleDefinition") && name.equals("fromRole"))
                || owner.endsWith("/RoleExtensionRegistrar") || owner.endsWith("/RoleExtensionEntrypoint");
        boolean privateAccess = (owner.startsWith("java/lang/reflect/")
                && (name.equals("setAccessible") || name.equals("trySetAccessible")))
                || (owner.equals("java/lang/invoke/MethodHandles") && name.equals("privateLookupIn"));
        if (direct || privateAccess) fail(caller + " calls " + owner + "." + name);
    }

    @Test void roleResourcesArePairedAndDecodeOffline() throws IOException {
        var definitions = new TreeSet<ResourceLocation>();
        var presentations = new TreeSet<ResourceLocation>();
        try (var files = Files.walk(RESOURCES)) {
            for (Path file : files.filter(Files::isRegularFile).toList()) {
                String name = RESOURCES.relativize(file).toString().replace(File.separatorChar, '/');
                assertFalse(name.endsWith(".mixins.json"), name);
                if (name.endsWith(".accesswidener")) {
                    assertFalse(Files.readString(file).contains("net/minecraft/world/item/ItemCooldowns"), name);
                }
                var role = ROLE.matcher(name);
                if (!role.matches()) continue;
                var id = ResourceLocation.fromNamespaceAndPath(role.group(2), role.group(3));
                var json = read(file);
                if (role.group(1).equals("assets")) {
                    assertDoesNotThrow(() -> checkAssets(id, json, name), name);
                    presentations.add(id);
                } else {
                    String mode = json.has("load_mode") ? json.get("load_mode").getAsString() : "replace";
                    assertTrue(Set.of("merge", "replace", "disabled").contains(mode), name);
                    if (mode.equals("disabled")) continue;
                    assertDoesNotThrow(() -> checkData(json, mode), name);
                    // A merge can target a lower pack whose presentation is supplied there.
                    if (!mode.equals("merge")) definitions.add(id);
                }
            }
        }
        assertFalse(definitions.isEmpty(), "No role definitions found");
        assertEquals(definitions, presentations, "Role data and client resources must match");
    }

    private static JsonObject read(Path file) throws IOException {
        try (var input = new JsonReader(Files.newBufferedReader(file))) {
            var value = new Gson().getAdapter(JsonElement.class).read(input);
            assertEquals(JsonToken.END_DOCUMENT, input.peek(), file.toString());
            assertTrue(value.isJsonObject(), file.toString());
            return value.getAsJsonObject();
        }
    }

    private static void checkData(JsonObject json, String mode) throws ReflectiveOperationException {
        fields(json, "$schema", "load_mode", "faction", "legacy_aliases", "spawn", "skills", "components",
                "state_slot", "win_predicate");
        if (json.has("faction")) {
            var faction = ResourceLocation.CODEC.parse(JsonOps.INSTANCE, json.get("faction")).getOrThrow();
            assertEquals("starrailexpress", faction.getNamespace());
            assertTrue(Set.of("civilian", "vigilante", "killer", "loose_end").contains(faction.getPath()), faction.toString());
        }
        if (json.has("spawn")) fields(json.getAsJsonObject("spawn"), "weight", "min_players", "max_count", "incompatible_roles");
        var handlers = new HashSet<ResourceLocation>();
        if (json.has("skills")) for (var skill : json.getAsJsonArray("skills")) {
            fields(skill.getAsJsonObject(), "slot", "handler", "cooldown_ticks", "initial_charges", "show_on_hud");
            var handler = ResourceLocation.CODEC.parse(JsonOps.INSTANCE, skill.getAsJsonObject().get("handler")).getOrThrow();
            assertTrue(handlers.add(handler), "Duplicate skill handler " + handler);
        }
        // Fabric registry construction requires a running loader. Decode the envelope with
        // the production codec and each payload with its own production component codec.
        var envelope = json.deepCopy();
        var components = envelope.remove("components");
        if (mode.equals("merge") && !envelope.has("faction")) envelope.addProperty("faction", "starrailexpress:inherit");
        codec("RoleFileDefinition").parse(JsonOps.INSTANCE, envelope).getOrThrow();
        if (components != null) for (var entry : components.getAsJsonObject().entrySet()) {
            component(entry.getKey()).parse(JsonOps.INSTANCE, entry.getValue()).getOrThrow();
        }
    }

    // Only the test runtime contains the SRE implementation. Resolve public codec fields
    // without exposing any implementation classes on an addon's compile classpath.
    private static Codec<?> codec(String type) throws ReflectiveOperationException {
        var owner = Class.forName("io.wifi.starrailexpress.api.registry." + type);
        return (Codec<?>) owner.getField("CODEC").get(null);
    }

    private static Codec<?> component(String key) throws ReflectiveOperationException {
        if (key.equals("starrailexpress:interaction_handler")) return ResourceLocation.CODEC.fieldOf("handler").codec();
        String type = switch (key) {
            case "starrailexpress:role_change_policy" -> "Policy";
            case "starrailexpress:cooldown_rule" -> "Cooldown";
            case "starrailexpress:movement_input_rule" -> "Movement";
            case "starrailexpress:interaction_audit" -> "Interaction";
            case "starrailexpress:combat_rule" -> "Combat";
            case "starrailexpress:shop_catalog" -> "Shop";
            case "starrailexpress:container_policy" -> "Container";
            case "starrailexpress:voice_and_audio_rule" -> "Audio";
            case "starrailexpress:client_perception" -> "Perception";
            case "starrailexpress:catalog_visibility" -> "Visibility";
            default -> throw new IllegalArgumentException("Unknown role component " + key);
        };
        return codec("RoleComponents$" + type);
    }

    private static void checkAssets(ResourceLocation id, JsonObject json, String source)
            throws ReflectiveOperationException {
        var assets = Class.forName("io.wifi.starrailexpress.api.registry.RoleAssets");
        assets.getMethod("decode", ResourceLocation.class, JsonObject.class, String.class)
                .invoke(null, id, json, source);
        if (json.has("localization")) {
            for (var key : json.getAsJsonObject("localization").entrySet())
                assertFalse(key.getValue().getAsString().isBlank(), key.getKey());
        }
    }

    private static void fields(JsonObject object, String... allowed) {
        var unknown = new TreeSet<>(object.keySet());
        unknown.removeAll(Arrays.asList(allowed));
        assertTrue(unknown.isEmpty(), "Unknown fields " + unknown);
    }
}
