"""Test case for bare dict types (dict without type parameters)."""

import io
import subprocess
import sys
import tempfile
from pathlib import Path

import loguru
import msgspec
import pytest

from msgspec_serde_codegen import generate
from tests.utils import create_cli_binary


class BareDictStruct(msgspec.Struct):
    """Struct with bare dict type (no type parameters)."""
    name: str
    metadata: dict


class TypedDictStruct(msgspec.Struct):
    """Struct with typed dict for comparison."""
    name: str
    metadata: dict[str, int]


TEST_DIR = Path(__file__).parent
CRATE_DIR = TEST_DIR / "bare_dict_crate"


@pytest.fixture(scope="module")
def cli_binary() -> Path:
    """Generate Rust code for bare dict struct and build CLI binary."""
    generate(
        output_path=CRATE_DIR,
        rust_crate_name="bare-dict-types",
        structs=[BareDictStruct],
    )
    main_content = """
use std::env;
use std::fs;
use bare_dict_types::BareDictStruct;

fn main() {
    let args: Vec<String> = env::args().collect();
    let input_path = &args[1];
    let output_path = &args[2];

    let json_str = fs::read_to_string(input_path).expect("failed to read input");
    let value: BareDictStruct = serde_json::from_str(&json_str).expect("failed to deserialize");
    let out = serde_json::to_string(&value).expect("failed to serialize");
    fs::write(output_path, out).expect("failed to write output");
}
"""
    return create_cli_binary(CRATE_DIR, "bare-dict-types", main_content)


def test_bare_dict_logs_warning() -> None:
    """Test that using bare dict logs a warning."""
    # Capture loguru output by adding a custom sink
    captured_messages: list[str] = []
    
    def sink(message: loguru._handler.Message) -> None:
        captured_messages.append(str(message))
    
    # Remove default handler and add our capturing handler
    loguru.logger.remove()
    handler_id = loguru.logger.add(sink, format="{message}")
    
    try:
        generate(
            output_path=Path(tempfile.mkdtemp()) / "test_crate",
            rust_crate_name="test-bare-dict",
            structs=[BareDictStruct],
        )
    finally:
        # Restore default handler
        loguru.logger.remove(handler_id)
        loguru.logger.add(sys.stderr)
    
    captured_output = "".join(captured_messages)
    assert "Bare 'dict' type detected" in captured_output
    assert "serde_json::Value" in captured_output


def test_bare_dict_generates_serde_value() -> None:
    """Test that bare dict generates serde_json::Value type in Rust."""
    import tempfile
    from pathlib import Path
    
    tmp_dir = Path(tempfile.mkdtemp()) / "verify_crate"
    generate(
        output_path=tmp_dir,
        rust_crate_name="verify-bare-dict",
        structs=[BareDictStruct],
    )
    
    lib_rs = (tmp_dir / "src" / "lib.rs").read_text()
    assert "serde_json::Value" in lib_rs
    assert "metadata: serde_json::Value" in lib_rs


def test_bare_dict_with_complex_types(cli_binary: Path) -> None:
    """Test that bare dict works with arbitrary JSON data via serde_json::Value."""
    instance = BareDictStruct(
        name="test",
        metadata={
            "string_val": "hello",
            "int_val": 42,
            "nested": {"key": "value"},
            "array": [1, 2, 3],
        },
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
        decoded = msgspec.json.decode(rs_json.read_bytes(), type=BareDictStruct)
        assert decoded.name == instance.name
        assert decoded.metadata == instance.metadata


def test_typed_dict_no_warning() -> None:
    """Test that typed dict does not log a warning."""
    captured_messages: list[str] = []
    
    def sink(message: loguru._handler.Message) -> None:
        captured_messages.append(str(message))
    
    # Remove default handler and add our capturing handler
    loguru.logger.remove()
    handler_id = loguru.logger.add(sink, format="{message}")
    
    try:
        generate(
            output_path=Path(tempfile.mkdtemp()) / "test_crate",
            rust_crate_name="test-typed-dict",
            structs=[TypedDictStruct],
        )
    finally:
        # Restore default handler
        loguru.logger.remove(handler_id)
        loguru.logger.add(sys.stderr)
    
    captured_output = "".join(captured_messages)
    assert "Bare 'dict' type detected" not in captured_output
