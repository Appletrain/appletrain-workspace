import copy
import unittest

if __package__:
    from .verify_hotpaths import validate, validate_revision
else:
    from verify_hotpaths import validate, validate_revision


class HotpathTest(unittest.TestCase):
    def setUp(self):
        self.original = dict(duel=dict(isolatedReads=100, measuredReads=2000, allocatedBytes=10000000),
                             hud=dict(pixelMatches=36, immediateFlushes=4329, managedFlushes=4329, meshSubmissions=4200, sha256='a'*64),
                             isolation=dict(emptyReads=100000, allocatedBytes=14400000))
        self.current = copy.deepcopy(self.original)
        self.current['duel']['allocatedBytes'] = 1000000
        self.current['hud']['managedFlushes'] = 126
        self.current['hud']['meshSubmissions'] = 100
        self.current['isolation']['allocatedBytes'] = 0
        self.current['exit'] = dict(cleared=2, idleTicks=2000, allocatedBytes=0)

    def test_original_skips_only_savings_gates(self):
        validate(self.original, record_baseline=True)
        with self.assertRaises(ValueError):
            validate(self.original)
        self.original['duel']['isolatedReads'] -= 1
        with self.assertRaises(ValueError):
            validate(self.original, record_baseline=True)

    def test_same_pixels_required(self):
        validate(self.current, baseline=self.original)
        self.current['hud']['sha256'] = 'b'*64
        with self.assertRaisesRegex(ValueError, 'pixels differ'):
            validate(self.current, baseline=self.original)

    def test_idle_counter_required(self):
        for count in (-1, 100000, 14400000):
            self.current['isolation']['allocatedBytes'] = count
            with self.assertRaises(ValueError):
                validate(self.current)

    def test_exit_cleanup_required(self):
        for field, bad in (('cleared', 0), ('idleTicks', 20), ('allocatedBytes', 2000)):
            result = copy.deepcopy(self.current)
            result['exit'][field] = bad
            with self.assertRaises(ValueError):
                validate(result)

    def test_reject_missing_or_unchanged_savings(self):
        for section in ('duel', 'hud', 'isolation'):
            original = copy.deepcopy(self.original)
            original[section] = self.current[section]
            with self.assertRaises(ValueError):
                validate(self.current, baseline=original)

    def test_missing_and_unchanged_mesh_submission_counts(self):
        self.current['hud']['meshSubmissions'] = self.original['hud']['meshSubmissions']
        with self.assertRaisesRegex(ValueError, 'mesh reduction'):
            validate(self.current, baseline=self.original)
        del self.current['hud']['meshSubmissions']
        with self.assertRaisesRegex(ValueError, 'mesh submissions'):
            validate(self.current)

    def test_refinement_preserves_output_and_zero_idle_allocation(self):
        self.current['roster'] = dict(sha256='d'*64, reads=100)
        previous = copy.deepcopy(self.current)
        previous['hud']['meshSubmissions'] += 100
        previous['duel']['allocatedBytes'] += 20000
        previous['exit']['allocatedBytes'] += 1000000
        validate_revision(previous, self.current)
        for section in ('roster', 'hud'):
            changed = copy.deepcopy(self.current)
            changed[section]['sha256'] = 'b'*64
            with self.assertRaisesRegex(ValueError, 'output changed'):
                validate_revision(previous, changed)
