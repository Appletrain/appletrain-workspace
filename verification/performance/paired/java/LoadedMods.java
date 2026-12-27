package test;

import net.fabricmc.loader.api.FabricLoader;

/** Validate the resolved Fabric graph inside each JVM, including the dev jars supplied via Loom. */
public final class LoadedMods {
    private LoadedMods() {}

    public static void check() {
        for (String expected : System.getProperty("perf.mods").split(",")) {
            String id = expected.split("=", 2)[0];
            var mod = FabricLoader.getInstance().getModContainer(id).orElseThrow(
                    () -> new IllegalStateException("Missing mod " + id));
            String actual = id + "=" + mod.getMetadata().getVersion().getFriendlyString();
            if (!expected.equals(actual)) throw new IllegalStateException("Expected " + expected + ", got " + actual);
        }
    }
}
