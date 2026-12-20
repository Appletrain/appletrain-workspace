package org.appletrain.verification.support;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;

final class CatalogTest {
    @Test
    void packagedEntryMatchesTheRegisteredCallback() throws IOException {
        try (var stream = CatalogTest.class.getResourceAsStream("/data/probe_b/sre_roles/watch.json")) {
            assertNotNull(stream);
            JsonObject role = JsonParser.parseReader(new InputStreamReader(stream, StandardCharsets.UTF_8)).getAsJsonObject();
            var entries = role.getAsJsonObject("components").getAsJsonObject("starrailexpress:shop_catalog")
                    .getAsJsonArray("entries");
            assertEquals(1, entries.size());
            JsonObject entry = entries.get(0).getAsJsonObject();
            assertEquals(Support.OFFER_ID, entry.get("offer_id").getAsString());
            assertEquals(Support.OFFER_ITEM, entry.get("item").getAsString());
            assertEquals(Support.OFFER_COST, entry.get("cost").getAsInt());
            assertFalse(entry.has("max_purchases"));
        }
    }
}
