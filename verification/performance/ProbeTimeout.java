import com.sun.net.httpserver.HttpServer;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.MethodInsnNode;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

/** Inspect the loaded dependency without initializing it. Exercise the two HTTP policies on loopback only. */
public final class ProbeTimeout {
    private static final Duration LIMIT = Duration.ofMillis(250);
    private static final int DELAY_MS = 1000;

    private static void checkDependency() throws IOException {
        var type = new ClassNode();
        new ClassReader("dev.upcraft.datasync.DataSyncMod").accept(type, ClassReader.SKIP_DEBUG);
        List<String> calls = new ArrayList<>();
        for (var method : type.methods) {
            for (var insn : method.instructions) {
                if (!(insn instanceof MethodInsnNode call)) continue;
                if (method.name.equals("<clinit>") && call.owner.equals(type.name)) calls.add("init." + call.name);
                if (method.name.equals("checkInternetAccess")) calls.add(call.name);
            }
        }
        if (!calls.containsAll(List.of("init.checkInternetAccess", "newHttpClient", "send"))
                || calls.contains("timeout") || calls.contains("connectTimeout")) {
            throw new AssertionError("Re-evaluate the upstream probe before using this model");
        }
    }

    /** One shared asynchronous result for concurrent consumers. This is an experiment, never installed in game. */
    private static final class BoundedProbe {
        private CompletableFuture<String> once;
        synchronized CompletableFuture<String> get(HttpClient client, URI uri) {
            if (once == null) {
                HttpRequest request = HttpRequest.newBuilder(uri).timeout(LIMIT).build();
                once = client.sendAsync(request, HttpResponse.BodyHandlers.discarding())
                        .handle((response, error) -> {
                            if (error instanceof CompletionException wrapped) error = wrapped.getCause();
                            if (error == null) return "response";
                            if (error instanceof HttpTimeoutException) return "timeout";
                            if (error instanceof IOException) return "unavailable";
                            throw new CompletionException(error);
                        });
            }
            return once;
        }
    }

    public static void main(String[] args) throws Exception {
        checkDependency();
        StringBuilder rows = new StringBuilder("scenario,policy,trial,ms,outcome\n");
        AtomicInteger hits = new AtomicInteger();
        var server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        try (var executor = Executors.newVirtualThreadPerTaskExecutor();
             var legacy = HttpClient.newBuilder().proxy(HttpClient.Builder.NO_PROXY).build();
             var bounded = HttpClient.newBuilder().proxy(HttpClient.Builder.NO_PROXY).connectTimeout(LIMIT).build()) {
            server.setExecutor(executor);
            server.createContext("/", exchange -> {
                try (exchange) {
                    hits.incrementAndGet();
                    if (exchange.getRequestURI().getPath().equals("/slow")) Thread.sleep(DELAY_MS);
                    exchange.sendResponseHeaders(204, -1);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });
            server.start();
            try {
                URI base = URI.create("http://127.0.0.1:" + server.getAddress().getPort());
                for (String scenario : List.of("normal", "slow", "unavailable")) {
                    if (scenario.equals("unavailable")) server.stop(0);
                    URI uri = base.resolve("/" + scenario);
                    for (int i = 0; i < 5; i++) {
                        for (boolean limit : new boolean[]{i % 2 == 1, i % 2 == 0}) {
                            int before = hits.get();
                            long start = System.nanoTime();
                            String outcome;
                            if (limit) {
                                var probe = new BoundedProbe();
                                var result = probe.get(bounded, uri);
                                for (int n = 1; n < 32; n++) {
                                    if (result != probe.get(bounded, uri)) throw new AssertionError("Probe duplicated");
                                }
                                outcome = result.get(3, TimeUnit.SECONDS);
                            } else {
                                try {
                                    legacy.send(HttpRequest.newBuilder(uri).build(), HttpResponse.BodyHandlers.discarding());
                                    outcome = "response";
                                } catch (IOException e) {
                                    outcome = "unavailable";
                                }
                            }
                            double elapsed = (System.nanoTime() - start) / 1e6;
                            String expected = scenario.equals("unavailable") ? "unavailable"
                                    : scenario.equals("slow") && limit ? "timeout" : "response";
                            if (!expected.equals(outcome) || hits.get() - before != (scenario.equals("unavailable") ? 0 : 1)) {
                                throw new AssertionError(scenario + " expected " + expected + " got " + outcome);
                            }
                            rows.append(String.format(Locale.ROOT, "%s,%s,%d,%.3f,%s%n", scenario,
                                    limit ? "bounded" : "synchronous", i + 1, elapsed, outcome));
                        }
                    }
                }
            } finally {
                server.stop(0);
            }
        }
        Files.writeString(Path.of("probe.csv"), rows);
    }
}
