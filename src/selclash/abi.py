"""Read Solidity ABIs and turn them into selectors."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .keccak import selector

# Solidity accepts these short forms; the ABI normally has the long form, but
# hand-written and older artifacts do not.
_ALIASES = {
    "uint": "uint256",
    "int": "int256",
    "fixed": "fixed128x18",
    "ufixed": "ufixed128x18",
    "byte": "bytes1",
}


class AbiError(ValueError):
    """The file is not something this tool can read as an ABI."""


@dataclass(frozen=True)
class Function:
    signature: str
    selector: str
    source: str


def canonical_type(entry: dict) -> str:
    """Return the canonical type string for one ABI input/output entry."""
    raw = entry.get("type")
    if not isinstance(raw, str):
        raise AbiError(f"ABI entry without a type: {entry!r}")

    if raw.startswith("tuple"):
        components = entry.get("components")
        if not isinstance(components, list):
            raise AbiError(f"tuple entry without components: {entry!r}")
        inner = ",".join(canonical_type(component) for component in components)
        return f"({inner}){raw[len('tuple'):]}"

    if raw.endswith("]") or "[" in raw:
        base, _, suffix = raw.partition("[")
        base = _ALIASES.get(base, base)
        return f"{base}[{suffix}"

    return _ALIASES.get(raw, raw)


def canonical_signature(entry: dict) -> str:
    """Return name(type,type,...) for an ABI function entry."""
    name = entry.get("name")
    if not isinstance(name, str) or not name:
        raise AbiError(f"ABI entry without a name: {entry!r}")
    inputs = entry.get("inputs") or []
    if not isinstance(inputs, list):
        raise AbiError(f"ABI entry with malformed inputs: {entry!r}")
    return f"{name}({','.join(canonical_type(item) for item in inputs)})"


def load_abi(path: str | Path) -> list[dict]:
    """Load an ABI from a bare ABI array or a solc/Foundry artifact."""
    file_path = Path(path)
    try:
        data = json.loads(file_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise AbiError(f"{file_path}: no such file") from None
    except json.JSONDecodeError as exc:
        raise AbiError(f"{file_path}: not valid JSON ({exc})") from None

    if isinstance(data, dict):
        for key in ("abi", "ABI"):
            if key in data:
                data = data[key]
                break
        else:
            raise AbiError(f"{file_path}: JSON object has no 'abi' key")

    if not isinstance(data, list):
        raise AbiError(f"{file_path}: expected a list of ABI entries")
    return data


def functions(abi: list[dict], source: str) -> list[Function]:
    """Return every function in *abi* with its signature and selector."""
    found: list[Function] = []
    for entry in abi:
        if not isinstance(entry, dict):
            raise AbiError(f"{source}: ABI entry is not an object: {entry!r}")
        if entry.get("type", "function") != "function":
            continue
        signature = canonical_signature(entry)
        found.append(Function(signature=signature, selector=selector(signature), source=source))
    return found
