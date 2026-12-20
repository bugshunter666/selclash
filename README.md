# selclash

[![ci](https://github.com/bugshunter666/selclash/actions/workflows/ci.yml/badge.svg)](https://github.com/bugshunter666/selclash/actions/workflows/ci.yml)

Find 4-byte selector collisions in Solidity ABIs, including a proxy ABI against an implementation ABI.

## Why this exists

Every external function in a contract is identified by the first four bytes of the Keccak-256 hash of its canonical signature. That is a 4-byte namespace: 4,294,967,296 values, shared by every function that is reachable through the same address.

Two different signatures can land on the same selector. It is rare, but it is not theoretical, and it is not only a curiosity:

- `transferFrom(address,address,uint256)` and `gasprice_bit_ether(int128)` both hash to `0x23b872dd`. You can check that with this tool, with `eth_call`, or in any 4-byte directory.
- In a proxy, the implementation's functions and the proxy's own admin functions answer to the same selector space. A clash between them means a caller who meant one function reaches the other, which is a privilege problem, not a cosmetic one.

The usual way people check is to paste signatures into a web directory one at a time. This does the whole ABI, offline, and can fail a build.

## What a collision is, and what it is not

A collision is a fact about two signatures, not a finding. On its own it is not an exploit, and this tool does not claim one: it reports that two functions share a selector, and says nothing about severity or reachability.

Where it can matter:

- a proxy whose admin functions and implementation functions share the selector space;
- a multicall or batching contract that dispatches on the same four bytes for different targets;
- a contract exposing two functions that a frontend, keeper or bot calls by selector.

Whether any of that is exploitable depends on the code around it: who can call what, what the fallback does, and whether both functions are ever reachable through the same dispatcher. That judgement is yours. selclash will tell you a collision exists; it will not tell you it is a vulnerability.

## Install

```
pipx install git+https://github.com/bugshunter666/selclash
```

There is no PyPI package; install it from the repository, as above. From a checkout, `pip install .` works the same way.

Requires Python 3.9 or newer. No third-party dependencies: Keccak-256 is implemented in the package, because `hashlib.sha3_256` is NIST SHA3 and produces different digests. That implementation is tested against the published vectors for the empty string and for `abc`, and against the ERC-20 selectors listed under Tests below.

## Usage

One ABI on its own, checking for internal collisions:

```
$ selclash examples/erc20.json
selclash 0.1.0
1 ABI file(s), 5 functions, 5 distinct selectors.

examples/erc20.json: 5 functions, 5 distinct selectors

No selector collisions.
```

A proxy ABI against an implementation ABI:

```
$ selclash examples/erc20.json --against examples/legacy-pricing.artifact.json
selclash 0.1.0
2 ABI file(s), 7 functions, 6 distinct selectors.

examples/erc20.json: 5 functions, 5 distinct selectors
examples/legacy-pricing.artifact.json: 2 functions, 2 distinct selectors

1 selector collision(s):

  0x23b872dd
    gasprice_bit_ether(int128)  (examples/legacy-pricing.artifact.json)
    transferFrom(address,address,uint256)  (examples/erc20.json)
```

Both outputs above are from a run on 20 December 2026, selclash 0.1.0, Python 3.10.12, on the files in `examples/`.

Machine-readable output:

```
$ selclash examples/erc20.json --against examples/legacy-pricing.artifact.json --json
{
  "version": "0.1.0",
  "files": [
    {
      "path": "examples/erc20.json",
      "functions": 5,
      "distinct_selectors": 5
    },
    {
      "path": "examples/legacy-pricing.artifact.json",
      "functions": 2,
      "distinct_selectors": 2
    }
  ],
  "functions": 7,
  "distinct_selectors": 6,
  "collisions": [
    {
      "selector": "0x23b872dd",
      "signatures": [
        {
          "signature": "gasprice_bit_ether(int128)",
          "sources": [
            "examples/legacy-pricing.artifact.json"
          ]
        },
        {
          "signature": "transferFrom(address,address,uint256)",
          "sources": [
            "examples/erc20.json"
          ]
        }
      ]
    }
  ],
  "collision_count": 1
}
```

In CI, fail the job when anything collides:

```
selclash out/Proxy.json --against out/Implementation.json --fail-on-collision
```

### Input files

Either a bare ABI array (`[...]`, what `forge inspect Contract abi` and `solc --abi` print) or a whole artifact with an `abi` key (Foundry's `out/Contract.sol/Contract.json`, Hardhat's `artifacts/.../Contract.json`). `constructor`, `event`, `error`, `fallback` and `receive` entries are ignored: only functions have selectors.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Ran, no collision, or a collision found without `--fail-on-collision` |
| 1 | Collision found and `--fail-on-collision` was passed |
| 2 | A file could not be read as an ABI |

## What it does not do

- It compares only the ABIs you pass it. It does not look at contracts deployed on a chain: a signature that exists somewhere on mainnet but not in your files is never reported. If you want the chain, feed it the ABIs you pulled from it.
- It reads ABI JSON, not bytecode. Recovering an ABI from deployed bytecode, or checking selectors inside bytecode, is a different tool (selcheck), not this one.
- It reads ABIs, not Solidity source. It cannot see a function that is not in the ABI you gave it, and it does not compile anything.
- It does not know which functions are `onlyOwner` or otherwise guarded. A collision between two public functions and a collision between an admin function and a user function look the same to it; the impact is yours to judge.
- It does not query 4-byte directories. A collision is only reported when both signatures are in the ABIs you passed, not when one of them exists somewhere on mainnet.
- It does not check event topics (32-byte, so a different problem), storage slots, or bytecode.
- Keccak-256 is pure Python. Measured on 20 December 2026, selclash 0.1.0, Python 3.10.12: 5,000 selectors in 1.87 s, and a 5,000-function ABI through the CLI in 1.95 s. Fine for ABIs; do not use it to hash megabytes.

## Tests

```
python3 -m unittest discover -s tests -v
```

31 tests, standard library `unittest`, no network and no fixtures from anyone's machine: Keccak-256 against published vectors, the ERC-20 selectors that every implementation must produce, canonical type handling including tuples and arrays, artifact loading, the documented `0x23b872dd` pair, and the CLI exit codes. Count measured on 20 December 2026 on selclash 0.1.0.

CI runs the suite on Python 3.9, 3.10, 3.11 and 3.12 on ubuntu-22.04, plus a CLI smoke test.

## License

MIT. See `LICENSE`.
