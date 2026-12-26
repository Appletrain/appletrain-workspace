import unittest

if __package__:
    from . import tails
else:
    import tails


class TailsTest(unittest.TestCase):
    def test_only_tick_work_and_end_callbacks_count(self):
        raw = dict(side='server', gapsNs=[50] * 100, ticksNs=[5] * 99 + [15], tailsNs=[5] * 100)
        data = tails.attribute(raw, [(4979, 'java', 'pace'), (4980, 'java', 'chunks'),
                                     (4999, 'java', 'chunks'), (5000, 'java', 'outside')])
        self.assertEqual(data['1'], dict(events=1, sampledEvents=1, samples={'java': {'chunks': 2}}))

    def test_frame_boundary_belongs_to_next_frame(self):
        raw = dict(side='client', gapsNs=[10, 20, 30] + [1] * 97)
        data = tails.attribute(raw, [(-1, 'java', 'outside'), (29, 'java', 'duel'),
                                     (30, 'native', 'graphics'), (60, 'native', 'other')])
        self.assertEqual(data['1']['samples'], {'native': {'graphics': 1}})
        self.assertEqual(data['5']['samples']['java'], {'duel': 1})
        self.assertEqual(data['5']['sampledEvents'], 3)

    def test_empty_samples_keep_denominator_and_round_up(self):
        data = tails.attribute(dict(side='client', gapsNs=[19] * 101), [])
        self.assertEqual(data['1'], dict(events=2, sampledEvents=0, samples={}))
        self.assertEqual(data['5']['events'], 6)

    def test_ties_keep_original_order(self):
        data = tails.attribute(dict(side='client', gapsNs=[10] * 100), [(11, 'native', 'present')])
        self.assertEqual(data['1']['sampledEvents'], 0)
        self.assertEqual(data['5']['sampledEvents'], 1)
