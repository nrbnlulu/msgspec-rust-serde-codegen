"""Test case for builtin scalar types."""

import subprocess
import tempfile
from pathlib import Path

import msgspec
import pytest

from msgspec_serde_codegen import generate
from tests.utils import create_cli_binary


class BuiltinTypes(msgspec.Struct):
    a_bool: bool
    a_int: int
    a_float: float
    a_str: str
    a_none: None = None


TEST_DIR = Path(__file__).parent
CRATE_DIR = TEST_DIR / "crate"
BINARY_NAME = "builtins-cli"


@pytest.fixture(scope="module")
def cli_binary() -> Path:
    generate(
        output_path=CRATE_DIR,
        rust_crate_name="builtins-types",
        structs=[BuiltinTypes],
    )
    main_content = """
use std::env;
use std::fs;
use builtins_cli::BuiltinTypes;

fn main() {
    let args: Vec<String> = env::args().collect();
    let input_path = &args[1];
    let output_path = &args[2];

    let json_str = fs::read_to_string(input_path).expect("failed to read input");
    let value: BuiltinTypes = serde_json::from_str(&json_str).expect("failed to deserialize");
    let out = serde_json::to_string(&value).expect("failed to serialize");
    fs::write(output_path, out).expect("failed to write output");
}
"""
    return create_cli_binary(CRATE_DIR, BINARY_NAME, main_content)


def test_builtin_types(cli_binary: Path) -> None:
    instance = BuiltinTypes(a_bool=True, a_int=42, a_float=3.14, a_str="hello")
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
        assert msgspec.json.decode(rs_json.read_bytes(), type=BuiltinTypes) == instance
