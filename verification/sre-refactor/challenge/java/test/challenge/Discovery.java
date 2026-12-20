package test.challenge;

import com.habitrain.core.api.role.v3.state.RoleStateApi;
import io.wifi.starrailexpress.api.registry.RoleBootstrap;
import io.wifi.starrailexpress.api.registry.RoleClientBootstrap;
import net.fabricmc.loader.api.FabricLoader;

import java.util.function.Consumer;
import java.util.stream.Collectors;

/** Observe the unmodified Fabric discovery list and the order committed by the role host. */
final class Discovery {
    private static final String VARIANT = System.getProperty("probe.variant", "f");

    static String observer() {
        return VARIANT.equals("both_late") ? "probe_z" : "probe_a";
    }

    private static <T> void providers(String side, String key, Class<T> type, Consumer<String> note) {
        var raw = FabricLoader.getInstance().getEntrypointContainers(key, type).stream()
                .map(container -> container.getProvider().getMetadata().getId())
                .filter(id -> id.startsWith("probe_")).collect(Collectors.joining(","));
        note.accept("order=" + side + " " + raw);
        String expected = VARIANT.equals("both_ab") ? "probe_a,probe_b" : "probe_b," + observer();
        if (!raw.equals(expected)) throw new AssertionError("Unexpected " + side + " discovery " + raw);
    }

    static void common(Consumer<String> note) {
        providers("server", RoleBootstrap.KEY, RoleBootstrap.class, note);
        String actual = RoleStateApi.instance().specs().stream().map(slot -> slot.id())
                .filter(id -> id.getPath().equals("progress") && id.getNamespace().startsWith("probe_"))
                .map(id -> id.getNamespace()).collect(Collectors.joining(","));
        note.accept("order=common " + actual);
        String sorted = VARIANT.equals("both_late") ? "probe_b,probe_z" : "probe_a,probe_b";
        if (!actual.equals(sorted)) throw new AssertionError("Unexpected state declaration order " + actual);
    }

    static void client(Consumer<String> note) {
        providers("client", RoleClientBootstrap.KEY, RoleClientBootstrap.class, note);
    }
}
