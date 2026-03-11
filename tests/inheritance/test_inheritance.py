"""Test case for struct inheritance (serde flatten)."""

import json
import shutil
import subprocess
from pathlib import Path

import msgspec
import pytest

from msgspec_serde_codegen import generate
from tests.utils import create_cli_binary


class Base(msgspec.Struct):
    a: int
    label: str


class Derived(Base):
    b: str
    value: float


TEST_DIR = Path(__file__).parent
CRATE_DIR = TEST_DIR / "generated"
BINARY_NAME = "inheritance-cli"

MAIN_CONTENT = """
use std::env;
use std::fs;
use inheritance_cli::Derived;

fn main() {
    let args: Vec<String> = env::args().collect();
    let input_path = &args[1];
    let output_path = &args[2];

    let json_str = fs::read_to_string(input_path).expect("failed to read input");
    let value: Derived = serde_json::from_str(&json_str).expect("failed to deserialize");
    let out = serde_json::to_string(&value).expect("failed to serialize");
    fs::write(output_path, out).expect("failed to write output");
}
"""


@pytest.fixture(scope="module")
def cli_binary() -> Path:
    generate(
        output_path=CRATE_DIR,
        rust_crate_name="inheritance-types",
        structs=[Derived],
    )
    return create_cli_binary(CRATE_DIR, BINARY_NAME, MAIN_CONTENT)


def test_inheritance(cli_binary: Path) -> None:
    # JSON is flat because serde(flatten) merges base fields
    test_data = {"a": 1, "label": "hello", "b": "world", "value": 2.5}
    tmp_dir = TEST_DIR.parent / "tmp" / "inheritance"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    py_json = tmp_dir / "py.json"
    rs_json = tmp_dir / "rs.json"
    try:
        py_json.write_text(json.dumps(test_data))
        result = subprocess.run(
            [str(cli_binary), str(py_json), str(rs_json)],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, f"binary failed:\n{result.stderr}"
        assert json.loads(rs_json.read_text()) == test_data
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
