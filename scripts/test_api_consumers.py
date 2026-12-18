"""Regression tests for type and invocation detection in the release constant pool."""

import struct
import unittest

from audit_api_consumers import ROLES, WALLET, constant_pool, references


def method_pool(owner, name, descriptor, kind=10):
    def utf8(value):
        data = value.encode()
        return b"\x01" + struct.pack(">H", len(data)) + data

    # Include a two-slot long and a method handle like an invokedynamic bootstrap.
    header = struct.pack(">IHHH", 0xCAFEBABE, 0, 65, 10)
    return constant_pool(header + utf8(owner) + b"\x07\x00\x01" + utf8(name) + utf8(descriptor)
                         + struct.pack(">BHHBHH", 12, 3, 4, kind, 2, 5)
                         + b"\x05" + bytes(8) + b"\x0f\x05\x00\x06")


class InvocationTests(unittest.TestCase):
    def test_forbidden_method_references(self):
        for name in ("addToBalance", "setBalance"):
            with self.subTest(name=name):
                self.assertEqual(references(method_pool(WALLET, name, "(I)V")), ({WALLET}, {name}))
        for name in ("registerRole", "registerBuiltin"):
            with self.subTest(name=name):
                self.assertEqual(references(method_pool(ROLES, name, "(LRole;)LRole;")), ({ROLES}, {name}))

    def test_unrelated_methods_and_new_signatures_are_allowed(self):
        for owner, name, descriptor in [
            ("example/Wallet", "addToBalance", "(I)V"),
            (WALLET, "addToBalance", "(II)V"),
            (WALLET, "award", "(ILCategory;)V"),
            ("example/Role", "registerAs", "(LId;)Z"),
        ]:
            with self.subTest(owner=owner, name=name):
                self.assertEqual(references(method_pool(owner, name, descriptor, 11)), ({owner}, set()))

    def test_invalid_input_fails_closed(self):
        with self.assertRaises(ValueError):
            constant_pool(b"not a class")
        with self.assertRaisesRegex(ValueError, "tag"):
            constant_pool(struct.pack(">IHHHB", 0xCAFEBABE, 0, 65, 2, 255))
