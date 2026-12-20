"""The same reviewed inventory must protect the input lock and built candidate."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from build_order import build_order
from release import ROOT, inputs
from release_plan import SCOPE, inventory, read_json, require_full, save
from test_release import jar


class ReleaseScopeTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.manifest = read_json(ROOT / 'workspace.manifest.json')
        self.presets = read_json(ROOT / 'workspace.presets.json')
        self.approval = read_json(SCOPE)
        self.approval['approved'] = True
        self.modules = build_order(self.manifest)
        self.dist = self.root / 'dist'
        for mod in self.modules:
            jar(self.dist, mod['id'] + '.jar', mod['mod_id'], mod['version'])
        self.info = inventory(self.dist, self.modules, self.presets)
        self.scope = self.root / 'scripts/release-scope.json'
        mock = patch('release_plan.SCOPE', self.scope)
        mock.start()
        self.addCleanup(mock.stop)
        mock = patch('release.ROOT', self.root)
        mock.start()
        self.addCleanup(mock.stop)

    def prepare(self):
        save(self.scope, self.approval)
        save(self.root / 'workspace.manifest.json', self.manifest)
        save(self.root / 'workspace.presets.json', self.presets)

    def check_both(self, pattern):
        self.prepare()
        with self.assertRaisesRegex(ValueError, pattern):
            inputs(self.root)
        with self.assertRaisesRegex(ValueError, pattern):
            require_full(self.info)

    def test_complete(self):
        self.prepare()
        for mod in self.modules:
            wrapper = self.root / mod['dir'] / 'gradle/wrapper'
            wrapper.mkdir(parents=True)
            (wrapper / 'gradle-wrapper.properties').write_text('gradle-9.6.1-bin.zip')
            (wrapper / 'gradle-wrapper.jar').write_bytes(b'test')
        with patch('release.revision', return_value='a' * 40), patch('release.shared_inputs', return_value={}):
            lock = inputs(self.root)
        self.assertEqual(set(lock['commits']) - {'@workspace'}, self.info['mods'].keys())
        self.assertEqual(lock['scope']['revision'], self.approval['revision'])
        require_full(self.info)

    def test_pending_is_only_usable_for_local_checks(self):
        self.approval['approved'] = False
        self.check_both('awaits review')
        require_full(self.info, local=True)

    def test_missing(self):
        self.manifest['mods'].remove(next(m for m in self.modules if m['id'] == 'timegap'))
        del self.info['mods']['timegap']
        self.check_both('timegap')

    def test_same_size_swap(self):
        next(m for m in self.modules if m['id'] == 'timegap')['id'] = 'other'
        self.info['mods']['other'] = self.info['mods'].pop('timegap')
        self.check_both('other.*timegap')

    def test_extra(self):
        mod = dict(self.modules[-1], id='other', mod_id='other', dir='mods/other', repo='Appletrain/other')
        self.manifest['mods'].append(mod)
        self.info['mods']['other'] = dict(self.info['mods']['timegap'], id='other', dir=mod['dir'], repo=mod['repo'])
        self.check_both('other')

    def test_duplicate_dir(self):
        self.modules[-1]['dir'] = self.modules[0]['dir']
        self.info['mods'][self.modules[-1]['id']]['dir'] = self.modules[0]['dir']
        self.check_both('duplicate dir')

    def test_duplicate_mod_id(self):
        self.modules[-1]['mod_id'] = self.modules[0]['mod_id']
        self.info['mods'][self.modules[-1]['id']]['id'] = self.modules[0]['mod_id']
        self.check_both('duplicate mod_id')

    def test_unknown_source(self):
        self.modules[-1]['repo'] = 'unknown'
        self.info['mods'][self.modules[-1]['id']]['repo'] = 'unknown'
        self.check_both(self.modules[-1]['id'])

    def test_missing_production_provider(self):
        self.presets['PRODUCTION_V5'].clear()
        self.check_both('PRODUCTION_V5')

    def test_incomplete_or_ambiguous_report(self):
        self.prepare()
        for change in (dict(scope='subset'), dict(unknown=['timegap'])):
            with self.assertRaisesRegex(ValueError, 'full workspace'):
                require_full(dict(self.info, **change))
        del self.info['sides']['server']['vanilla-override.jar']
        with self.assertRaisesRegex(ValueError, 'vanilla-override'):
            require_full(self.info)
        duplicate = deepcopy(self.modules[0])
        with self.assertRaisesRegex(ValueError, 'Duplicate module id'):
            inventory(self.dist, self.modules + [duplicate], self.presets)

    def test_no_module_can_disappear_from_both_sides(self):
        self.prepare()
        self.info['mods']['timegap']['environment'] = 'invalid'
        for side in self.info['sides'].values():
            del side['timegap.jar']
        for local in (True, False):
            with self.assertRaisesRegex(ValueError, 'environment for timegap'):
                require_full(self.info, local=local)
