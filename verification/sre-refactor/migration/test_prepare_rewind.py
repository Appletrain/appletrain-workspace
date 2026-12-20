from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest import mock

if __package__:
    from . import prepare_rewind as rewind
else:
    import prepare_rewind as rewind


class RewindProposalTests(unittest.TestCase):
    def test_source_patch_is_pinned_and_limited_to_the_listener(self):
        patch = (rewind.trial.HERE / "timegap-keep-source.patch").read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(rewind.PATCH_SHA256, sha256(patch).hexdigest())
        headers = [line for line in patch.decode().splitlines() if line.startswith(("--- ", "+++ "))]
        self.assertEqual([f"--- a/{rewind.HANDLER.as_posix()}", f"+++ b/{rewind.HANDLER.as_posix()}"], headers)

    def test_changed_patch_stops_before_any_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "timegap-keep-source.patch").write_bytes(b"unexpected")
            with mock.patch.object(rewind.trial, "HERE", root), mock.patch.object(rewind.trial, "prepare") as first:
                with self.assertRaisesRegex(ValueError, "Unexpected source-retention patch"):
                    rewind.prepare(root, root / "out")
                first.assert_not_called()

    def test_workspace_or_existing_input_cannot_be_a_target(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            base = root / "build/base"
            base.mkdir(parents=True)
            with mock.patch.object(rewind.trial, "ROOT", root):
                for source, target in ((base, root / "outside"), (base, base), (base, base / "inside"),
                                       (root, root / "build/trial"), (base, root / "build")):
                    with self.subTest(target=target), self.assertRaisesRegex(ValueError, "independent input"):
                        rewind.prepare(source, target)
            self.assertEqual([], list(base.iterdir()))


if __name__ == "__main__":
    unittest.main()
