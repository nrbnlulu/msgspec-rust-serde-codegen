"""Test case for tagged union types."""

import subprocess
import tempfile
from pathlib import Path
from typing import Union

import msgspec
import pytest

from msgspec_serde_codegen import generate
from tests.utils import create_cli_binary


class Foo(msgspec.Struct, tag=True):
    x: int


class Bar(msgspec.Struct, tag=True):
    y: str


class Baz(msgspec.Struct, tag=True):
    z: float


class Container(msgspec.Struct):
    item: Union[Foo, Bar, Baz]


TEST_DIR = Path(__file__).parent
CRATE_DIR = TEST_DIR / "crate"


@pytest.fixture(scope="module")
def cli_binary() -> Path:
    generate(
        output_path=CRATE_DIR,
        rust_crate_name="unions",
        structs=[Container, Foo, Bar, Baz],
    )
    main_content = """
use std::env;
use std::fs;
use unions::Container;

fn main() {
    let args: Vec<String> = env::args().collect();
    let input_path = &args[1];
    let output_path = &args[2];

    let json_str = fs::read_to_string(input_path).expect("failed to read input");
    let value: Container = serde_json::from_str(&json_str).expect("failed to deserialize");
    let out = serde_json::to_string(&value).expect("failed to serialize");
    fs::write(output_path, out).expect("failed to write output");
}
"""
    # Use same name for binary and lib
    return create_cli_binary(CRATE_DIR, "unions", main_content)


def test_union_foo(cli_binary: Path) -> None:
    instance = Container(item=Foo(x=42))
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
        decoded = msgspec.json.decode(rs_json.read_bytes(), type=Container)
        assert decoded.item.x == 42


def test_union_bar(cli_binary: Path) -> None:
    instance = Container(item=Bar(y="hello"))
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
        decoded = msgspec.json.decode(rs_json.read_bytes(), type=Container)
        assert decoded.item.y == "hello"


def test_union_baz(cli_binary: Path) -> None:
    instance = Container(item=Baz(z=3.14))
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
        decoded = msgspec.json.decode(rs_json.read_bytes(), type=Container)
        assert decoded.item.z == 3.14
