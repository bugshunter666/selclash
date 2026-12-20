import contextlib
import io
import json
import unittest
from pathlib import Path

from selclash.cli import EXIT_COLLISION, EXIT_ERROR, EXIT_OK, main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
ERC20 = str(EXAMPLES / "erc20.json")
LEGACY = str(EXAMPLES / "legacy-pricing.artifact.json")


def run(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(argv)
    return code, out.getvalue()


class CleanAbi(unittest.TestCase):
    def test_erc20_has_no_collision(self):
        code, output = run([ERC20])
        self.assertEqual(code, EXIT_OK)
        self.assertIn("No selector collisions.", output)

    def test_events_are_not_counted_as_functions(self):
        code, output = run([ERC20, "--json"])
        report = json.loads(output)
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(report["functions"], 5)
        self.assertEqual(report["files"][0]["functions"], 5)


class Collisions(unittest.TestCase):
    def test_documented_pair_is_reported(self):
        code, output = run([ERC20, "--against", LEGACY, "--json"])
        report = json.loads(output)
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(report["collision_count"], 1)
        collision = report["collisions"][0]
        self.assertEqual(collision["selector"], "0x23b872dd")
        signatures = {entry["signature"] for entry in collision["signatures"]}
        self.assertEqual(signatures, {"transferFrom(address,address,uint256)", "gasprice_bit_ether(int128)"})

    def test_text_report_names_both_signatures_and_files(self):
        code, output = run([ERC20, "--against", LEGACY])
        self.assertEqual(code, EXIT_OK)
        self.assertIn("0x23b872dd", output)
        self.assertIn("transferFrom(address,address,uint256)", output)
        self.assertIn("gasprice_bit_ether(int128)", output)

    def test_fail_on_collision_returns_one(self):
        code, _ = run([ERC20, "--against", LEGACY, "--fail-on-collision"])
        self.assertEqual(code, EXIT_COLLISION)

    def test_fail_on_collision_does_not_fire_when_clean(self):
        code, _ = run([ERC20, "--fail-on-collision"])
        self.assertEqual(code, EXIT_OK)

    def test_same_signature_in_two_files_is_not_a_collision(self):
        # The same function in a proxy ABI and an implementation ABI is normal.
        code, output = run([ERC20, ERC20, "--json"])
        report = json.loads(output)
        self.assertEqual(code, EXIT_OK)
        self.assertEqual(report["collision_count"], 0)


class Errors(unittest.TestCase):
    def test_missing_file_returns_two(self):
        code, _ = run(["/nonexistent/abi.json"])
        self.assertEqual(code, EXIT_ERROR)

    def test_json_report_always_has_the_same_keys(self):
        _, output = run([ERC20, "--json"])
        report = json.loads(output)
        self.assertEqual(
            sorted(report),
            ["collision_count", "collisions", "distinct_selectors", "files", "functions", "version"],
        )


if __name__ == "__main__":
    unittest.main()
