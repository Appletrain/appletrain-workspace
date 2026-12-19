package com.habitrain.core.role.config;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

/** Preserve the exact inputs to the strict handshake so a client/server drift can be diagnosed. */
public final class PairDeclarations {
    private PairDeclarations() {}

    public static void capture() throws IOException {
        var output = Path.of("declarations.txt");
        if (!Files.exists(output)) {
            Files.write(output, RoleManifestDefinitionCollector.canonicalRows().stream().sorted().toList());
        }
    }
}
