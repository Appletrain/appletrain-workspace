from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import compare_steady40 as compare
else:
    import compare_steady40 as compare


class ComparisonTests(unittest.TestCase):
    def test_gameplay_only_columns_survive_mixed_case_export(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'summary.csv'
            compare.save_rows(path, [dict(run='fixed40'), dict(run='murder40',delayedHeapMiB=321)])
            result = compare.read(path)
            self.assertEqual(result[0]['delayedHeapMiB'], '')
            self.assertEqual(result[1]['delayedHeapMiB'], '321')

    def test_full_rate_can_hide_a_stall(self):
        # A 150 ms interval followed by two catch-up ticks.
        times = [50 * i for i in range(61)]
        times[26:29] = [1400, 1401, 1402]
        records = [dict(server=5975 + i, elapsed_ns=t*10**6, late_ns=(t-i*50)*10**6,
                        interval_ns=(t-times[max(0,i-1)])*10**6) for i,t in enumerate(times)]
        ticks = [dict(mspt_ns=1_000_000) for _ in times[1:]]
        ticks[25]['mspt_ns'] = 146_000_000
        with patch.object(compare, 'read', return_value=records):
            stats = compare.pace(Path('paced'), ticks)
        self.assertEqual(stats['tps'], 20)
        self.assertEqual(stats['max_gap_ms'], 150)
        self.assertEqual(stats['save_gap_ms'], 150)
        self.assertEqual(stats['save_ms'], 146)
        self.assertEqual(stats['next_on_time_tick'], 29)
        self.assertEqual(stats['slowest_20_ms'], 1100)
        self.assertLess(stats['min_in_1s'], 20)

    def test_includes_post_tick_work_only_in_extended_measurement(self):
        batches = [dict(round=1, phase='join', engine_ns=50_000_000),
                   dict(round=1, phase='leave', engine_ns=57_000_000)]
        samples = [dict(round=1, wall_to_end_ns=60_000_000, main_cpu_ns=59_000_000, allocated_bytes=1048576),
                   dict(round=1, wall_to_end_ns=80_000_000, main_cpu_ns=79_000_000, allocated_bytes=1048576)]
        with patch.object(compare, 'read', side_effect=[batches, samples]):
            row, = compare.burst(Path('burst'), 1)
        self.assertEqual(row['join_over50'], 0)
        self.assertEqual(row['exit_ms'], 57)
        self.assertEqual(row['window_total_ms'], 140)
        self.assertEqual(row['window_cpu_ms'], 138)
        self.assertEqual(row['window_alloc_mib'], 2)
        self.assertEqual(row['window_peak_ms'], 80)


if __name__ == '__main__':
    unittest.main()
