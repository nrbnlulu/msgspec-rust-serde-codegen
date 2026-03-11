"""Test case for enum types."""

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
    GREEN = "green"


class Status(enum.IntEnum):
    PENDING = 1
    DONE = 2
    FAILED = 3


class WithEnums(msgspec.Struct):
    color: Color
    status: Status


TEST_DIR = Path(__file__).parent
CRATE_DIR = TEST_DIR / "generated"
BINARY_NAME = "enums-cli"

MAIN_CONTENT = """
use std::env;
use std::fs;
use enums_cli::WithEnums;

fn main() {
    let args: Vec<String> = env::args().collect();
    let input_path = &args[1];
    let output_path = &args[2];

    let json_str = fs::read_to_string(input_path).expect("failed to read input");
    let value: WithEnums = serde_json::from_str(&json_str).expect("failed to deserialize");
    let out = serde_json::to_string(&value).expect("failed to serialize");
    fs::write(output_path, out).expect("failed to write output");
}
"""


@pytest.fixture(scope="module")
def cli_binary() -> Path:
    generate(
        output_path=CRATE_DIR,
        rust_crate_name="enums-types",
        structs=[WithEnums],
    )
    return create_cli_binary(CRATE_DIR, BINARY_NAME, MAIN_CONTENT)


def _run(cli_binary: Path, instance: WithEnums) -> WithEnums:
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
        return msgspec.json.decode(rs_json.read_bytes(), type=WithEnums)


def test_enum_types(cli_binary: Path) -> None:
    instance = WithEnums(color=Color.RED, status=Status.PENDING)
    assert _run(cli_binary, instance) == instance


def test_all_enum_variants(cli_binary: Path) -> None:
    for color, status in [
        (Color.RED, Status.PENDING),
        (Color.BLUE, Status.DONE),
        (Color.GREEN, Status.FAILED),
    ]:
        instance = WithEnums(color=color, status=status)
        assert _run(cli_binary, instance) == instance
