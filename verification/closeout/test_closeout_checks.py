import unittest

from closeout_checks import client_result


def client_log(preset):
    rows = ["Suika client HUD bindings and labels passed"]
    for i in range(6):
        rows.append(f"client profile={preset} override={str(preset == 'PRODUCTION_V5').lower()}")
        rows.append(f"replay READY match{i}")
        rows.extend(f"cost{j} delta=1" for j in range(13))
        if i:
            rows.extend(["joined local multiplayer peer", "switching to singleplayer next",
                         "role catalog matched 100 roles " + "a" * 64])
    return "\n".join("[acceptance] " + r for r in rows)


class PresetTest(unittest.TestCase):
    def test_each_world_uses_requested_preset_and_provider(self):
        for profile in ("CLASSIC", "PRODUCTION_V5"):
            report = client_result(client_log(profile), profile)
            self.assertEqual(report["transitions"], 10)
            self.assertEqual(report["profile"], profile)

    def test_mixed_missing_or_incorrect_provider_is_rejected(self):
        log = client_log("CLASSIC")
        for changed in (log.replace("override=false", "override=true", 1),
                        log.replace("CLASSIC", "PRODUCTION_V5", 1),
                        log.replace("client profile=", "missing profile=", 1),
                        client_log("PRODUCTION_V5")):
            with self.assertRaisesRegex(ValueError, "preset"):
                client_result(changed, "CLASSIC")
        with self.assertRaisesRegex(ValueError, "preset"):
            client_result(log)
