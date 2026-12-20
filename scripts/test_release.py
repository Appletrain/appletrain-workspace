"""T32 and T34. Use local, disposable workspaces and real ZIP/JAR metadata."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

from release_plan import deployment, digest, inventory, require_full
from release import checkout_repo, revision, archive, restore, shared_inputs, validate_acceptance, verify_wrapper, WRAPPER


def jar(folder, name, mod_id, version="1", **kwargs):
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as z:
        z.writestr("fabric.mod.json", json.dumps(dict(id=mod_id, version=version, **kwargs)))
    return path


class CandidateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.dist = self.root / 'dist'
        self.mods = [dict(id=n, mod_id=n, depends_on=[], version='1') for n in ['base', 'addon']]
        self.presets = {'PRODUCTION_V5': ['addon'], 'CLASSIC': []}
        jar(self.dist, 'base.jar', 'base', provides=['base_api'])
        jar(self.dist, 'addon.jar', 'addon', depends={'base_api': '*'}, suggests={'optional': '*'})

    def test_start_contract_must_match_for_both_inventory_and_actual_install(self):
        marker = 'starrailexpress_lifecycle_v2'
        info = inventory(self.dist, self.mods, self.presets)
        pair = self.root / 'pair'
        modules = [dict(id=mod, mod_id=mod, version='1', depends_on=[])
                   for mod in ('starrailexpress', 'habitrain_core')]
        presets = {k: [] for k in self.presets}
        for engine, bridge in ((False, False), (True, False), (False, True), (True, True)):
            for folder in (self.dist, pair):
                jar(folder, 'renamed.jar', 'starrailexpress', provides=[marker] if engine else [])
                jar(folder, 'bridge.jar', 'habitrain_core', depends={marker: '*'} if bridge else {})
            if engine == bridge:
                inventory(pair, modules, presets)
                deployment(self.dist, info, 'client')
            else:
                with self.assertRaisesRegex(ValueError, 'Incompatible start lifecycle'):
                    inventory(pair, modules, presets)
                with self.assertRaisesRegex(ValueError, 'Incompatible start lifecycle'):
                    deployment(self.dist, info, 'server')
        jar(self.dist, 'duplicate.jar', 'habitrain_core')
        with self.assertRaisesRegex(ValueError, 'Duplicate upstream'):
            deployment(self.dist, info, 'client')

    def test_ignored_wrapper_does_not_make_a_reproducible_lock(self):
        repo = self.root / 'timegap'
        repo.mkdir()
        def git(*args):
            subprocess.run(['git', '-C', str(repo), *args], check=True, capture_output=True)
        git('init', '-q')
        (repo / '.gitignore').write_text('*.jar\n')
        for name in WRAPPER:
            file = repo / name
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_bytes(b'fixture')
        git('add', '.')
        git('-c', 'user.name=Fixture', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'wrapper')
        with self.assertRaisesRegex(ValueError, 'wrapper missing from HEAD.*gradle-wrapper.jar'):
            verify_wrapper(repo)

    def test_verification_packages_cannot_be_deployed_as_external_dependencies(self):
        info = inventory(self.dist, self.mods, self.presets)
        for mod_id in ('probe_a', 'probe_b', 'sre_lifecycle_pair'):
            jar(self.dist, 'renamed.jar', mod_id)
            with self.assertRaisesRegex(ValueError, 'Verification mod'):
                deployment(self.dist, info, 'server')
        child = jar(self.root, 'child.jar', 'different_name', custom={'appletrain:verification': True})
        outer = jar(self.dist, 'renamed.jar', 'container', jars=[{'file': 'META-INF/jars/role.jar'}])
        with ZipFile(outer, 'a') as archive:
            archive.write(child, 'META-INF/jars/role.jar')
        with self.assertRaisesRegex(ValueError, 'different_name.*role.jar'):
            deployment(self.dist, info, 'client')

    def test_T32_subset_cannot_pass_as_full_or_hide_missing_repo(self):
        (self.dist / 'addon.jar').unlink()
        info = inventory(self.dist, self.mods, self.presets, selected=['base'])
        self.assertEqual(info['scope'], 'subset')
        self.assertEqual(info['unknown'], ['addon'])
        with self.assertRaises(ValueError):
            require_full(info)
        with self.assertRaises(ValueError):
            inventory(self.dist, self.mods, self.presets)
        with self.assertRaises(ValueError):
            require_full(inventory(self.dist, self.mods[:1], {'CLASSIC': [], 'PRODUCTION_V5': []}))

    def test_T32_runtime_edges_and_presets_are_independent(self):
        info = inventory(self.dist, self.mods, self.presets)
        self.assertEqual(info['mods']['addon']['runtime'], {'base_api': '*'})
        self.assertEqual(info['mods']['addon']['build'], [])
        self.assertEqual(info['mods']['addon']['optional'], {'optional': '*'})
        self.assertIn('addon', info['presets']['PRODUCTION_V5'])
        self.assertFalse(info['presets']['CLASSIC'])

    def test_T32_same_name_substitution_and_compile_headers(self):
        info = inventory(self.dist, self.mods, self.presets)
        for side in ['client', 'server']:
            deployment(self.dist, info, side)
        jar(self.dist, 'addon.jar', 'addon', description='changed')
        with self.assertRaisesRegex(ValueError, 'addon.jar'):
            deployment(self.dist, info, 'client')
        for classifier in ['api', 'role-api', 'dev']:
            extra = jar(self.dist, f'extra-{classifier}.jar', 'extra')
            with self.assertRaisesRegex(ValueError, 'classifier'):
                deployment(self.dist, info, 'server')
            extra.unlink()

    def test_renamed_classifier_is_not_an_external_mod(self):
        info = inventory(self.dist, self.mods, self.presets)
        extra = self.dist / 'harmless.jar'
        with ZipFile(extra, 'w') as z:
            z.writestr('example/Role.class', 'test')
        info['api'] = {'base-api.jar': digest(extra)}
        with self.assertRaisesRegex(ValueError, 'Renamed compile classifier'):
            deployment(self.dist, info, 'server')

    def test_local_pass_requires_both_profiles_and_client_proof(self):
        result = dict(status='local-pass', lifecycle=1, cheese_only=1, cheese_classic=1, artifacts=['hash'])
        with self.assertRaisesRegex(ValueError, 'server checks'):
            validate_acceptance(result, self.presets, ['hash'])
        for profile in self.presets:
            result[profile] = dict(roles=1, step_four=['T25', 'T26', 'T27', 'T28', 'T29'])
            result['core_' + profile] = 1
        with self.assertRaisesRegex(ValueError, 'client checks'):
            validate_acceptance(result, self.presets, ['hash'])
        result['status'] = 'headless-only'
        validate_acceptance(result, self.presets, ['hash'])
        with self.assertRaisesRegex(ValueError, 'local acceptance'):
            validate_acceptance(dict(result, artifacts=[]), self.presets, [])
        for invalid in (-1, 0, True):
            result['CLASSIC']['roles'] = invalid
            with self.assertRaisesRegex(ValueError, 'server checks'):
                validate_acceptance(result, self.presets, ['hash'])

    def test_lock_includes_pifu_vendor_fallback_only(self):
        jar(self.root / 'shared-libs', 'other.jar', 'other')
        libs = self.root / 'mods/pifu-mod/libs'
        jar(libs, 'habitrain_lottery-1.1.66.jar', 'stale')
        with self.assertRaisesRegex(ValueError, 'Missing Pifu'):
            shared_inputs(self.root)
        files = ['simplebedrockmodel-fabric-2.3.0.1+mc1.21.1.jar', 'mae-1.1.1.jar']
        for name in files:
            jar(libs, name, name)
        self.assertEqual(set(shared_inputs(self.root)), {'other.jar', *files})

    def test_T32_checkout_uses_locked_commit_not_moving_branch(self):
        repo = self.root / 'source'
        repo.mkdir()
        def git(*args):
            subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', *args],
                           cwd=repo, check=True, capture_output=True)
        git('init')
        path = repo / 'source.txt'
        path.write_text('first')
        git('add', 'source.txt')
        git('commit', '-m', 'first')
        sha = revision(repo)
        path.write_text('second')
        git('commit', '-am', 'second')
        other = self.root / 'checkout'
        checkout_repo(repo, other, sha)
        self.assertEqual((other / 'source.txt').read_text(), 'first')
        self.assertEqual(revision(other), sha)
        with self.assertRaises(ValueError):
            revision(other / '.git')

    def test_T34_restore_to_new_directory_preserves_transactions(self):
        pair = self.root / 'old'
        for side in ['client', 'server']:
            jar(pair / side / 'mods', 'base.jar', 'base')
            config = pair / side / 'config'
            config.mkdir()
            (config / 'profile.json').write_text('old')
        (pair / 'server/ledger').write_text('new transaction')
        backup, target = self.root / 'backup', self.root / 'restored'
        archive(pair, backup)
        external = digest(backup / 'files.json')
        restore(backup, target, manifest_sha256=external)
        self.assertEqual((target / 'client/config/profile.json').read_text(), 'old')
        self.assertFalse((target / 'server/ledger').exists())
        self.assertEqual((pair / 'server/ledger').read_text(), 'new transaction')
        with self.assertRaises(FileExistsError):
            restore(backup, pair)
        (backup / 'client/config/profile.json').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'profile.json'):
            restore(backup, self.root / 'bad')
        self.assertFalse((self.root / 'bad').exists())
        index = backup / 'files.json'
        changed = json.loads(index.read_bytes())
        changed['client/config/profile.json'] = digest(backup / 'client/config/profile.json')
        index.write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, 'files.json'):
            restore(backup, self.root / 'bad', manifest_sha256=external)
        self.assertFalse((self.root / 'bad').exists())

    def test_backup_rejects_partial_lifecycle_upgrade(self):
        pair = self.root / 'mixed'
        for side in ('client', 'server'):
            mods = pair / side / 'mods'
            jar(mods, 'engine.jar', 'starrailexpress', provides=['starrailexpress_lifecycle_v2'])
            jar(mods, 'core.jar', 'habitrain_core')
            (pair / side / 'config').mkdir()
        with self.assertRaisesRegex(ValueError, 'lifecycle'):
            archive(pair, self.root / 'backup')
        self.assertFalse((self.root / 'backup').exists())
