"""Test case for dict types."""

import enum
import subprocess
import tempfile
from pathlib import Path

import msgspec
import pytest

from msgspec_serde_codegen import generate
from tests.utils import create_cli_binary


class DictTypes(msgspec.Struct):
    str_to_int: dict[str, int]
    str_to_str: dict[str, str]
    str_to_float: dict[str, float]


class Item(msgspec.Struct):
    name: str
    value: int


class Status(enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    PENDING = "pending"


class DictWithComplexTypes(msgspec.Struct):
    str_to_list: dict[str, list[int]]
    str_to_object: dict[str, Item]
    str_to_enum: dict[str, Status]


TEST_DIR = Path(__file__).parent
CRATE_DIR = TEST_DIR / "crate"


@pytest.fixture(scope="module")
def cli_binary() -> Path:
    generate(
        output_path=CRATE_DIR,
        rust_crate_name="dicts-types",
        structs=[DictWithComplexTypes, Item],
    )
    main_content = """
use std::env;
use std::fs;
use dicts_types::DictWithComplexTypes;

fn main() {
    let args: Vec<String> = env::args().collect();
    let input_path = &args[1];
    let output_path = &args[2];

    let json_str = fs::read_to_string(input_path).expect("failed to read input");
    let value: DictWithComplexTypes = serde_json::from_str(&json_str).expect("failed to deserialize");
    let out = serde_json::to_string(&value).expect("failed to serialize");
    fs::write(output_path, out).expect("failed to write output");
}
"""
    return create_cli_binary(CRATE_DIR, "dicts-types", main_content)


def test_dict_with_complex_types(cli_binary: Path) -> None:
    instance = DictWithComplexTypes(
        str_to_list={
            "nums": [1, 2, 3],
            "more": [10, 20],
        },
        str_to_object={
            "first": Item(name="alpha", value=100),
            "second": Item(name="beta", value=200),
        },
        str_to_enum={
            "user1": Status.ACTIVE,
            "user2": Status.INACTIVE,
            "user3": Status.PENDING,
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
        decoded = msgspec.json.decode(rs_json.read_bytes(), type=DictWithComplexTypes)
        assert decoded.str_to_list == instance.str_to_list
        assert decoded.str_to_object == instance.str_to_object
        assert decoded.str_to_enum == instance.str_to_enum
