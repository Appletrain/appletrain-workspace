import net.fabricmc.api.EnvType;
import net.fabricmc.loader.impl.launch.knot.Knot;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.Type;
import org.objectweb.asm.tree.ClassNode;

import java.lang.reflect.Modifier;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.zip.ZipFile;

/** Resolve the actual targets of server-side mixins from remapped JARs, then run Knot transformations. */
public final class ExpandedSmoke {
    private static void readTargets(String entry, Map<String, Boolean> required) throws Exception {
        int separator = entry.indexOf('|');
        String path = entry.substring(separator + 1) + ".class";
        ClassNode node = new ClassNode();
        try (ZipFile jar = new ZipFile(Path.of("mods", entry.substring(0, separator)).toFile());
             var input = jar.getInputStream(jar.getEntry(path))) {
            new ClassReader(input).accept(node, ClassReader.SKIP_CODE);
        }
        if (node.invisibleAnnotations == null) throw new IllegalStateException("No annotations on " + path);
        boolean optional = node.invisibleAnnotations.stream()
                .anyMatch(a -> a.desc.equals("Lorg/spongepowered/asm/mixin/Pseudo;"));
        var mixin = node.invisibleAnnotations.stream()
                .filter(a -> a.desc.equals("Lorg/spongepowered/asm/mixin/Mixin;"))
                .findFirst().orElseThrow(() -> new IllegalStateException("Not a mixin: " + path));
        for (int i = 0; i < mixin.values.size(); i += 2) {
            String key = (String) mixin.values.get(i);
            if (!key.equals("value") && !key.equals("targets")) continue;
            for (Object target : (List<?>) mixin.values.get(i + 1)) {
                String name = target instanceof Type type ? type.getClassName() : target.toString().replace('/', '.');
                required.merge(name, !optional, Boolean::logicalOr);
            }
        }
    }

    public static void main(String[] args) throws Exception {
        Map<String, Boolean> targets = new TreeMap<>();
        for (String entry : Files.readAllLines(Path.of("mixins.list"))) readTargets(entry, targets);
        if (targets.isEmpty()) throw new IllegalStateException("No dedicated server targets found");
        var loader = new Knot(EnvType.SERVER).init(new String[]{"--nogui"});
        int count = 0;
        for (var target : targets.entrySet()) {
            String name = target.getKey();
            if (!target.getValue() && loader.getResource(name.replace('.', '/') + ".class") == null) {
                System.out.println("Optional missing " + name);
                continue;
            }
            System.out.println("Loading " + name);
            Class.forName(name, false, loader);
            count++;
        }
        // Verify widened field access in the production namespace.
        for (String field : List.of("class_2703.field_12369", "class_2168.field_9819",
                "class_3324.field_14347", "class_1657.field_7518")) {
            int split = field.indexOf('.');
            Class<?> owner = Class.forName("net.minecraft." + field.substring(0, split), false, loader);
            int access = owner.getField(field.substring(split + 1)).getModifiers();
            if ((field.startsWith("class_2703.") || field.startsWith("class_3324.")) && Modifier.isFinal(access)) {
                throw new IllegalStateException(field + " unexpectedly final");
            }
            System.out.println("Checked " + field + " " + Modifier.toString(access));
        }
        System.out.println("Successfully transformed " + count + " server targets via Knot");
    }
}
