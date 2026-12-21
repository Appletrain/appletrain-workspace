"""Unit tests for scripts/check_rollback_hygiene.py."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_rollback_hygiene as gate


class CheckRollbackHygieneTest(unittest.TestCase):
    def test_rejects_handrolled_inventory_rollback_without_checkpoint_api(self):
        src = """
        public class CustomMoment {
            void capture(ServerPlayer p) { ListTag t = new ListTag(); p.getInventory().save(t); }
            void restore(ServerPlayer p, ListTag t) { p.getInventory().clearContent(); p.getInventory().load(t); }
        }
        """
        violations = gate.audit_java_source("mods/demo/src/main/java/demo/CustomMoment.java", src)
        self.assertEqual(1, len(violations))
        self.assertIn("MatchCheckpointApi", violations[0])

    def test_accepts_inventory_rollback_using_checkpoint_api(self):
        src = """
        import io.wifi.starrailexpress.contract.match.MatchCheckpointApi;
        public class SafeMoment {
            void capture(ServerLevel l, ServerPlayer p) {
                MatchCheckpointApi.capture(l);
                ListTag t = new ListTag(); p.getInventory().save(t);
            }
            void restore(UUID id, MinecraftServer s, ServerPlayer p, ListTag t) {
                MatchCheckpointApi.restore(id, s);
                p.getInventory().load(t);
            }
        }
        """
        violations = gate.audit_java_source("mods/demo/src/main/java/demo/SafeMoment.java", src)
        self.assertEqual([], violations)

    def test_rejects_handrolled_item_entity_respawn_in_rollback_class(self):
        src = """
        import io.wifi.starrailexpress.contract.match.MatchCheckpointApi;
        public class MixedMoment {
            void f(ServerLevel l, ServerPlayer p, ListTag t) {
                MatchCheckpointApi.capture(l);
                p.getInventory().save(t);
                p.getInventory().load(t);
                ItemEntity e = new ItemEntity(l, 0, 0, 0, ItemStack.EMPTY);
            }
        }
        """
        violations = gate.audit_java_source("mods/demo/src/main/java/demo/MixedMoment.java", src)
        self.assertEqual(1, len(violations))
        self.assertIn("hand-rolls ItemEntity", violations[0])

    def test_rejects_sync_restore_inside_on_player_death(self):
        src = """
        public class BadTiming {
            void init() {
                OnPlayerDeath.EVENT.register((victim, reason) -> {
                    MatchCheckpointApi.restore(id, server);
                });
            }
        }
        """
        violations = gate.audit_java_source("mods/demo/src/main/java/demo/BadTiming.java", src)
        self.assertEqual(1, len(violations))
        self.assertIn("OnPlayerDeath.EVENT", violations[0])

    def test_allows_deferred_restore_inside_on_player_death(self):
        src = """
        public class GoodTiming {
            void init() {
                OnPlayerDeath.EVENT.register((victim, reason) -> {
                    MatchCheckpointApi.restoreAfterCurrentTick(id, server, MatchCheckpointApi.RestoreOptions.defaults(), null);
                });
            }
        }
        """
        violations = gate.audit_java_source("mods/demo/src/main/java/demo/GoodTiming.java", src)
        self.assertEqual([], violations)

    def test_ignores_matches_inside_comments_and_strings(self):
        src = """
        public class CommentsOnly {
            // p.getInventory().save(t); p.getInventory().load(t);
            String doc = "OnPlayerDeath.EVENT.register(() -> MatchCheckpointApi.restore(id, server));";
        }
        """
        violations = gate.audit_java_source("mods/demo/src/main/java/demo/CommentsOnly.java", src)
        self.assertEqual([], violations)


if __name__ == "__main__":
    unittest.main()
