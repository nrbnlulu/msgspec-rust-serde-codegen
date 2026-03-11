"""Test case for vector types (lists of builtins, enums, inheritance)."""

import enum
import json
import shutil
import subprocess
from pathlib import Path

import msgspec
import pytest

from msgspec_serde_codegen import generate


class Color(enum.Enum):
    """String enum test."""

    RED = "red"
    BLUE = "blue"


class Base(msgspec.Struct):
    """Base struct."""

    a: int


class Derived(Base):
    """Derived struct."""

    b: str


class VectorTypes(msgspec.Struct):
    """Test struct with vector types."""

    ints: list[int]
    floats: list[float]
    strings: list[str]
    bools: list[bool]
    colors: list[Color]
    bases: list[Base]
    deriveds: list[Derived]


@pytest.fixture
def testcase_crate_path() -> Path:
    """Path to the generated Rust crate."""
    return Path(__file__).parent / "crate"


@pytest.fixture
def testcase_binary_name() -> str:
    """Name of the binary to run."""
    return "vectors-cli"


@pytest.fixture
def generated_crate(testcase_crate_path: Path) -> Path:
    """Generate the Rust crate from msgspec structs."""
    generate(
        output_path=testcase_crate_path,
        rust_crate_name="vectors-types",
        structs=[VectorTypes, Color, Base, Derived],
    )
    return testcase_crate_path


@pytest.fixture
def main_content() -> str:
    return """
use std::env;
use std::fs;
use vectors_cli::{VectorTypes};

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


def test_vector_types(cli_binary: Path) -> None:
    """Test that vector types are correctly serialized and deserialized."""
    tmp_dir = Path(__file__).parent.parent.parent / "tmp" / "vectors"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    py_json = tmp_dir / "py.json"
    rs_json = tmp_dir / "rs.json"
    try:
        test_data = {
            "ints": [1, 2, 3],
            "floats": [1.1, 2.2, 3.3],
            "strings": ["a", "b", "c"],
            "bools": [True, False, True],
            "colors": ["red", "blue", "red"],
            "bases": [{"a": 1}, {"a": 2}],
            "deriveds": [
                {"a": 10, "b": "hello"},
                {"a": 20, "b": "world"},
            ],
        }
        py_json.write_text(json.dumps(test_data))

        result = subprocess.run(
            [str(cli_binary), str(py_json), str(rs_json)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"binary failed:\n{result.stderr}"

        rs_data = json.loads(rs_json.read_text())
        assert rs_data == test_data
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
