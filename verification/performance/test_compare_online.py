import unittest

if __package__:
    from . import compare_online as compare
else:
    import compare_online as compare


def window():
    return dict(case='fixed40', round=1, players=40, ticks=6000, warmup=1200,
                mainCpuMsPerTick=2, over50=0, firstFullTick=-1)


def stages():
    return [dict(round="1", stage=name, wall_ns="2000000", cpu_ns="1300000", allocated_bytes="2048")
            for name in ("join", "start", "settle", "leave")]


class ComparisonTests(unittest.TestCase):
    def test_deltas_no_division_by_zero_or_percentage_on_cutoff(self):
        after = dict(window(), mainCpuMsPerTick=1.5, over50=4, firstFullTick=123)
        pair = compare.matched(window(), after, stages(), stages())
        self.assertEqual(pair['mainCpuMsPerTick_pct'], -25)
        self.assertEqual(pair['over50_delta'], 4)
        self.assertIsNone(pair['over50_pct'])
        self.assertIsNone(pair['firstFullTick_delta'])
        self.assertEqual(pair['joinMs_after'], 2)
        self.assertEqual(pair['joinKiB_before'], 2)

    def test_mismatch(self):
        for change in (dict(warmup=0), dict(players=39), dict(round=2), dict(ticks=6001)):
            with self.assertRaisesRegex(ValueError, 'Unmatched window'):
                compare.matched(window(), dict(window(), **change), stages(), stages())

    def test_missing_stage(self):
        with self.assertRaisesRegex(ValueError, 'Missing or duplicate'):
            compare.matched(window(), window(), stages(), stages()[:-1])

    def test_three_save_control_times_use_median(self):
        values = stages()
        for ms in (80, 100, 300):
            values.append(dict(values[0], stage='saveTwice', wall_ns=str(ms * 1_000_000)))
        self.assertEqual(compare.stages_by_round(values, 1)['saveTwiceMs'], 100)
        with self.assertRaisesRegex(ValueError, 'Missing or duplicate'):
            compare.stages_by_round(values[:-1], 1)


if __name__ == '__main__':
    unittest.main()
