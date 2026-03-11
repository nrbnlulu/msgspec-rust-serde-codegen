"""Test case for custom types (e.g., datetime -> chrono::DateTime)."""

import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import msgspec
import pytest

from msgspec_serde_codegen import CustomType, generate
from tests.utils import create_cli_binary


class Event(msgspec.Struct):
    name: str
    timestamp: datetime


TEST_DIR = Path(__file__).parent
CRATE_DIR = TEST_DIR / "crate"
BINARY_NAME = "custom-types-cli"


@pytest.fixture(scope="module")
def cli_binary() -> Path:
    custom_types = {
        datetime: CustomType(ty="chrono::DateTime<chrono::Utc>", use="chrono"),
    }
    generate(
        output_path=CRATE_DIR,
        rust_crate_name="custom-types-lib",
        structs=[Event],
        custom_types=custom_types,
    )
    main_content = """
use std::env;
use std::fs;
use custom_types_cli::Event;

fn main() {
    let args: Vec<String> = env::args().collect();
    let input_path = &args[1];
    let output_path = &args[2];

    let json_str = fs::read_to_string(input_path).expect("failed to read input");
    let value: Event = serde_json::from_str(&json_str).expect("failed to deserialize");
    let out = serde_json::to_string(&value).expect("failed to serialize");
    fs::write(output_path, out).expect("failed to write output");
}
"""
    cargo_deps = """
serde = { version = "1.0", features = ["derive"] }
serde_json = "1.0"
chrono = { version = "0.4", features = ["serde"] }
"""
    return create_cli_binary(CRATE_DIR, BINARY_NAME, main_content, cargo_deps)


def test_custom_datetime_type(cli_binary: Path) -> None:
    instance = Event(
        name="test_event",
        timestamp=datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc),
    )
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
        decoded = msgspec.json.decode(rs_json.read_bytes(), type=Event)
        assert decoded.name == instance.name
        assert decoded.timestamp == instance.timestamp
