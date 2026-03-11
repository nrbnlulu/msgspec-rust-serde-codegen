"""Test case for builtin scalar types."""

import json
import shutil
import subprocess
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
    a_bytes: bytes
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
    tmp_dir = TEST_DIR.parent.parent / "tmp" / "builtins"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    py_json = tmp_dir / "py.json"
    rs_json = tmp_dir / "rs.json"
    try:
        test_data = {
            "a_bool": True,
            "a_int": 42,
            "a_float": 3.14,
            "a_str": "hello",
            "a_bytes": [1, 2, 3, 4],
            "a_none": None,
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
