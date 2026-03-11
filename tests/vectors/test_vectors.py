"""Test case for list/vector types (builtins, enums, inheritance)."""

import enum
import subprocess
import tempfile
from pathlib import Path

import msgspec
import pytest

from msgspec_serde_codegen import generate
from tests.utils import create_cli_binary


class Color(enum.Enum):
    RED = "red"
    BLUE = "blue"


class Base(msgspec.Struct):
    x: int


class Derived(Base):
    y: str


class VectorTypes(msgspec.Struct):
    ints: list[int]
    strs: list[str]
    colors: list[Color]
    items: list[Derived]


TEST_DIR = Path(__file__).parent
CRATE_DIR = TEST_DIR / "generated"
BINARY_NAME = "vectors-cli"

MAIN_CONTENT = """
use std::env;
use std::fs;
use vectors_cli::VectorTypes;

fn main() {
    let args: Vec<String> = env::args().collect();
    let input_path = &args[1];
    let output_path = &args[2];

    let json_str = fs::read_to_string(input_path).expect("failed to read input");
    let value: VectorTypes = serde_json::from_str(&json_str).expect("failed to deserialize");
    let out = serde_json::to_string(&value).expect("failed to serialize");
    fs::write(output_path, out).expect("failed to write output");
}
"""


@pytest.fixture(scope="module")
def cli_binary() -> Path:
    generate(
        output_path=CRATE_DIR,
        rust_crate_name="vectors-types",
        structs=[VectorTypes],
    )
    return create_cli_binary(CRATE_DIR, BINARY_NAME, MAIN_CONTENT)


def _run(cli_binary: Path, instance: VectorTypes) -> VectorTypes:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        py_json = tmp_path / "py.json"
        rs_json = tmp_path / "rs.json"
        py_json.write_bytes(msgspec.json.encode(instance))
        result = subprocess.run(
            [str(cli_binary), str(py_json), str(rs_json)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"binary failed:\n{result.stderr}"
        return msgspec.json.decode(rs_json.read_bytes(), type=VectorTypes)


def test_vector_types(cli_binary: Path) -> None:
    instance = VectorTypes(
        ints=[1, 2, 3],
        strs=["a", "b", "c"],
        colors=[Color.RED, Color.BLUE, Color.RED],
        items=[Derived(x=1, y="hello"), Derived(x=2, y="world")],
    )
    assert _run(cli_binary, instance) == instance


def test_empty_vectors(cli_binary: Path) -> None:
    instance = VectorTypes(ints=[], strs=[], colors=[], items=[])
    assert _run(cli_binary, instance) == instance
