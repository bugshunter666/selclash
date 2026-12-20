import json
import tempfile
import unittest
from pathlib import Path

from selclash.abi import AbiError, canonical_signature, canonical_type, functions, load_abi


class CanonicalType(unittest.TestCase):
    def test_plain_types_pass_through(self):
        self.assertEqual(canonical_type({"type": "address"}), "address")
        self.assertEqual(canonical_type({"type": "bytes32"}), "bytes32")

    def test_short_forms_are_normalised(self):
        self.assertEqual(canonical_type({"type": "uint"}), "uint256")
        self.assertEqual(canonical_type({"type": "int"}), "int256")
        self.assertEqual(canonical_type({"type": "byte"}), "bytes1")

    def test_arrays_keep_their_suffix(self):
        self.assertEqual(canonical_type({"type": "uint256[]"}), "uint256[]")
        self.assertEqual(canonical_type({"type": "address[3]"}), "address[3]")
        self.assertEqual(canonical_type({"type": "uint[2][]"}), "uint256[2][]")

    def test_tuples_are_expanded(self):
        entry = {
            "type": "tuple[]",
            "components": [{"type": "address"}, {"type": "uint"}, {"type": "bytes"}],
        }
        self.assertEqual(canonical_type(entry), "(address,uint256,bytes)[]")

    def test_nested_tuples(self):
        entry = {
            "type": "tuple",
            "components": [
                {"type": "address"},
                {"type": "tuple", "components": [{"type": "uint"}, {"type": "bool"}]},
            ],
        }
        self.assertEqual(canonical_type(entry), "(address,(uint256,bool))")

    def test_missing_type_is_an_error(self):
        with self.assertRaises(AbiError):
            canonical_type({"name": "x"})


class CanonicalSignature(unittest.TestCase):
    def test_no_arguments(self):
        self.assertEqual(canonical_signature({"name": "totalSupply", "inputs": []}), "totalSupply()")

    def test_arguments_are_comma_separated_without_spaces(self):
        entry = {"name": "transfer", "inputs": [{"type": "address"}, {"type": "uint256"}]}
        self.assertEqual(canonical_signature(entry), "transfer(address,uint256)")

    def test_missing_name_is_an_error(self):
        with self.assertRaises(AbiError):
            canonical_signature({"inputs": []})


class LoadAbi(unittest.TestCase):
    def _write(self, payload) -> str:
        handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        with handle:
            json.dump(payload, handle)
        self.addCleanup(Path(handle.name).unlink)
        return handle.name

    def test_bare_abi_array(self):
        path = self._write([{"type": "function", "name": "pause", "inputs": []}])
        self.assertEqual(len(load_abi(path)), 1)

    def test_foundry_artifact_with_abi_key(self):
        path = self._write({"abi": [{"type": "function", "name": "pause", "inputs": []}], "bytecode": {"object": "0x"}})
        self.assertEqual(len(load_abi(path)), 1)

    def test_object_without_abi_key_is_an_error(self):
        path = self._write({"bytecode": {"object": "0x"}})
        with self.assertRaises(AbiError):
            load_abi(path)

    def test_missing_file_is_an_error(self):
        with self.assertRaises(AbiError):
            load_abi("/nonexistent/abi.json")

    def test_invalid_json_is_an_error(self):
        handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
        with handle:
            handle.write("{not json")
        self.addCleanup(Path(handle.name).unlink)
        with self.assertRaises(AbiError):
            load_abi(handle.name)


class Functions(unittest.TestCase):
    def test_only_functions_are_collected(self):
        abi = [
            {"type": "constructor", "inputs": []},
            {"type": "function", "name": "pause", "inputs": []},
            {"type": "event", "name": "Paused", "inputs": []},
            {"type": "error", "name": "Nope", "inputs": []},
            {"type": "fallback", "stateMutability": "payable"},
        ]
        found = functions(abi, source="test.json")
        self.assertEqual([item.signature for item in found], ["pause()"])

    def test_entries_without_a_type_are_treated_as_functions(self):
        # Older ABIs omit "type" on functions.
        found = functions([{"name": "pause", "inputs": []}], source="test.json")
        self.assertEqual(found[0].selector, "0x8456cb59")

    def test_source_is_recorded(self):
        found = functions([{"type": "function", "name": "pause", "inputs": []}], source="token.json")
        self.assertEqual(found[0].source, "token.json")


if __name__ == "__main__":
    unittest.main()
