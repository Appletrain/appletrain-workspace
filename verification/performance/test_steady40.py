from pathlib import Path
import unittest
from unittest.mock import patch

if __package__:
    from . import steady40
else:
    import steady40


def evidence(patched):
    stages, bursts, samples = [], [], []
    for n in range(1, 9):
        first = n * 750
        for phase in ('join', 'start', 'settle', 'leave'):
            stages.append(dict(round=n, stage=phase, wall_ns=120, cpu_ns=100, allocated_bytes=80))
        for i in range(28 if patched else 10):
            samples.append(dict(round=n, server_tick=first + i, engine_ns=200 + i,
                                wall_to_end_ns=250, main_cpu_ns=180, allocated_bytes=512))
        for i in range(20 if patched else 1):
            bursts.append(dict(round=n, phase='join', server_tick=first + i, engine_ns=200 + i,
                               players=2 if patched else 40, wall_ns=6 if patched else '',
                               cpu_ns=5 if patched else '', allocated_bytes=4 if patched else ''))
        bursts.append(dict(round=n, phase='leave', server_tick=first + 450, players=40, engine_ns=120))
    return {'stages.csv': stages, 'bursts.csv': bursts, 'join-window.csv': samples}


class SteadyTests(unittest.TestCase):
    def validate(self, files, patched=True):
        rows = [dict(round=n, players=40, reachable=0) for n in range(1, 9)]
        with patch.object(steady40.online, 'summarize', return_value=rows), \
                patch.object(steady40.online, 'read_csv', side_effect=lambda path: files[path.name]):
            return steady40.validate(Path('.'), 'network40' if patched else 'fresh40', patched)

    def test_complete_simultaneous_and_queued_admissions(self):
        for patched in (False, True):
            self.assertEqual(len(self.validate(evidence(patched), patched)), 8)

    def test_missing_or_extra_rows(self):
        for name in ('stages.csv', 'bursts.csv', 'join-window.csv'):
            for extra in (True, False):
                files = evidence(False)
                data = files[name]
                if extra:
                    data.append(dict(data[-1], round=9))
                else:
                    data.pop()
                with self.subTest(name=name, extra=extra), self.assertRaises(ValueError):
                    self.validate(files, False)

    def test_round_tick_order_and_counters(self):
        for name, index, change in (
            ('join-window.csv', 27, dict(round=2)),
            ('join-window.csv', 21, dict(server_tick=770)),
            ('join-window.csv', 2, dict(main_cpu_ns=0)),
            ('join-window.csv', 25, dict(allocated_bytes=-1)),
            ('join-window.csv', 26, dict(wall_to_end_ns='')),
            ('join-window.csv', 5, dict(engine_ns=206)),
            ('bursts.csv', 17, dict(round=2)),
            ('bursts.csv', 19, dict(server_tick=770)),
            ('bursts.csv', 2, dict(phase='other')),
            ('bursts.csv', 4, dict(players=1)),
            ('bursts.csv', 5, dict(cpu_ns=3)),
            ('bursts.csv', 20, dict(players=39)),
            ('bursts.csv', 20, dict(server_tick=777)),
            ('bursts.csv', 20, dict(server_tick=1500)),
            ('bursts.csv', 20, dict(engine_ns=0)),
        ):
            files = evidence(True)
            files[name][index].update(change)
            with self.subTest(name=name, index=index, change=change), self.assertRaises(ValueError):
                self.validate(files)

    def test_pacing_includes_save_and_allows_catch_up_after_slow_tick(self):
        samples = [dict(tick=i, server=5998+i, elapsed_ns=elapsed, interval_ns=gap, late_ns=late)
                   for i, (elapsed, gap, late) in enumerate([
                       (0, 0, 0), (50_000_000, 50_000_000, 0),
                       (112_000_000, 62_000_000, 12_000_000), (150_000_000, 38_000_000, 0)])]
        steady40.validate_clock(samples, 3)
        for change in (dict(tick=1), dict(server=5999), dict(elapsed_ns=0), dict(interval_ns=1), dict(late_ns=0)):
            rows = samples.copy()
            rows[2] = dict(rows[2], **change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                steady40.validate_clock(rows, 3)
        with self.assertRaises(ValueError):
            steady40.validate_clock(samples[:-1], 3)
        with self.assertRaises(ValueError):
            steady40.validate_clock([dict(s, server=s['server'] + 10) for s in samples], 3)


if __name__ == '__main__':
    unittest.main()
