import unittest

from selclash.keccak import keccak256, selector


class KeccakVectors(unittest.TestCase):
    """Vectors that are published and can be checked against any Keccak-256 implementation."""

    def test_empty_input(self):
        self.assertEqual(
            keccak256(b"").hex(),
            "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470",
        )

    def test_abc(self):
        self.assertEqual(
            keccak256(b"abc").hex(),
            "4e03657aea45a94fc7d47ba826c8d667c0d1e6e33a64a036ec44f58fa12d6c45",
        )

    def test_input_longer_than_one_block(self):
        # 136 bytes is the rate, so this crosses a block boundary and exercises the sponge.
        digest = keccak256(b"a" * 200)
        self.assertEqual(len(digest), 32)
        self.assertNotEqual(digest, keccak256(b"a" * 199))


class Erc20Selectors(unittest.TestCase):
    """ERC-20 selectors are fixed by the standard, so they test the whole path."""

    CASES = {
        "transfer(address,uint256)": "0xa9059cbb",
        "transferFrom(address,address,uint256)": "0x23b872dd",
        "approve(address,uint256)": "0x095ea7b3",
        "balanceOf(address)": "0x70a08231",
        "totalSupply()": "0x18160ddd",
    }

    def test_known_selectors(self):
        for signature, expected in self.CASES.items():
            with self.subTest(signature=signature):
                self.assertEqual(selector(signature), expected)

    def test_documented_collision_pair(self):
        # Two signatures that share 0x23b872dd. This pair is the example the README uses.
        self.assertEqual(
            selector("transferFrom(address,address,uint256)"),
            selector("gasprice_bit_ether(int128)"),
        )


if __name__ == "__main__":
    unittest.main()
