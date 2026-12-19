"""Step 05A — use javac output to exercise the same audit as the release JARs."""

import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import audit_api_consumers as api

COWBOY = "com/cowboymod/modifier/CowboyModifiers"
PROVIDER = "train-double-kghua"
CONSUMER = "cheese-role-pack"


class ContentAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.classes = Path(tmp.name)
        sources = {
            "CowboyModifiers": "package com.cowboymod.modifier; public class CowboyModifiers {}",
            "Direct": "package cheese; class Direct { com.cowboymod.modifier.CowboyModifiers item; }",
            "Lookup": 'package cheese; class Lookup { String key = "western_cowboy:gigantism"; }',
            "Role": "package base; public interface Role { void cast(); }",
            "Skill": "package cheese; class Skill { base.Role role; }",
        }
        for name, source in sources.items():
            (cls.classes / (name + '.java')).write_text(source, encoding='utf-8')
        subprocess.run(['javac', '-proc:none', '-d', str(cls.classes), *map(str, cls.classes.glob('*.java'))], check=True)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        root = patch.object(api, 'ROOT', self.root)
        root.start()
        self.addCleanup(root.stop)
        self.modules = []
        self.jars = {}
        for name in (CONSUMER, PROVIDER):
            self.modules.append(dict(id=name, mod_id=name, dir=name, layer=4, depends_on=[]))
            (self.root / name).mkdir()
            (self.root / name / 'build.gradle').write_text('modCompileOnly("org.agmas:star_rail_express:5.1:api")')
            self.jars[name] = self.root / (name + '.jar')
        self.pack(self.jars[PROVIDER], COWBOY)

    def pack(self, target, *names):
        with ZipFile(target, 'w') as jar:
            for name in names:
                jar.write(self.classes / (name + '.class'), name + '.class')

    def test_T30_id_query_vs_field_descriptor(self):
        self.pack(self.jars[CONSUMER], 'cheese/Lookup')
        self.assertFalse(api.audit(self.modules, self.jars)['violations'])
        self.pack(self.jars[CONSUMER], 'cheese/Direct')
        errors = api.audit(self.modules, self.jars)['violations']
        self.assertRegex(' '.join(errors), f'{CONSUMER}.*cheese/Direct.*{PROVIDER}.*{COWBOY}')

    def test_conflicting_ownership_stops_before_reference_resolution(self):
        self.pack(self.jars[CONSUMER], COWBOY)
        with self.assertRaisesRegex(ValueError, f'{COWBOY}.*{CONSUMER}.*{PROVIDER}'):
            api.audit(self.modules, self.jars)

    def test_other_source_sets_cannot_expose_late_provider(self):
        directory = self.root / CONSUMER
        path = directory / 'build/reports/compile-isolation.json'
        path.parent.mkdir(parents=True)
        data = {'module': CONSUMER, 'format': 2,
                'build_sha256': hashlib.sha256((directory / 'build.gradle').read_bytes()).hexdigest(),
                'tasks': {'compileJava': {'classes': ['base/Role.class'], 'jars': ['base-api.jar']},
                          'compilePrelaunchJava': {'classes': [COWBOY+'.class'], 'jars': []}}}
        path.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, f'compilePrelaunchJava.*{PROVIDER}.*{COWBOY}'):
            api.check_inputs(directory, CONSUMER, {'base/Role'}, set(),
                             owners={COWBOY: PROVIDER, 'base/Role': api.SRE})

    def test_T31_signature_change_considers_previous_consumers_and_unknowns(self):
        self.pack(self.jars[CONSUMER], 'cheese/Skill')
        self.modules[0]['depends_on'] = [api.SRE]
        self.modules.insert(0, dict(id=api.SRE, mod_id=api.SRE, dir='base', layer=1, depends_on=[], version='1'))
        base = self.root / 'base'
        libs = base / 'build/libs'
        libs.mkdir(parents=True)
        (base / 'build.gradle').touch()
        role_dir = base / 'src/roleApi'
        role_dir.mkdir(parents=True)
        declarations = role_dir / 'role.api'
        declarations.write_text('class base/Role public,interface\n  method cast public ()V - -\n')
        self.jars[api.SRE] = libs / 'game-1.jar'
        self.pack(self.jars[api.SRE], 'base/Role', 'cheese/Lookup')
        self.pack(libs / 'game-1-role-api.jar', 'base/Role')
        self.pack(libs / 'game-1-api.jar', 'cheese/Lookup')
        before = api.audit(self.modules, self.jars)
        self.assertFalse(before['violations'])
        declarations.write_text(declarations.read_text().replace('()V', '(I)V'))
        self.pack(self.jars[CONSUMER])
        current = api.audit(self.modules, self.jars)
        plan = self.modules + [dict(id='dependent', depends_on=[CONSUMER]), dict(id='not-built', depends_on=[])]
        current['consumers']['dependent'] = {'api_references': []}
        changes = api.impact(before, current, plan)
        self.assertIn('base/Role', changes['changed'])
        self.assertEqual(changes['consumers'], [CONSUMER])
        self.assertEqual(changes['recompile'], [CONSUMER, 'dependent'])
        self.assertEqual(changes['unknown'], ['not-built'])
