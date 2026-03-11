"""Test case for set[T] types: scalar, enum, object, union."""

import enum
import subprocess
import tempfile
from pathlib import Path
from typing import Union

import msgspec
import pytest

from msgspec_serde_codegen import generate
from tests.utils import create_cli_binary


class Color(enum.Enum):
    RED = "red"
    BLUE = "blue"
    GREEN = "green"


class Point(msgspec.Struct, frozen=True):
    x: int
    y: int


class TagA(msgspec.Struct, tag=True, frozen=True):
    value: int


class TagB(msgspec.Struct, tag=True, frozen=True):
    label: str


class SetTypes(msgspec.Struct):
    ints: set[int]
    strs: set[str]
    colors: set[Color]
    points: set[Point]
    tags: set[Union[TagA, TagB]]


TEST_DIR = Path(__file__).parent
CRATE_DIR = TEST_DIR / "crate"

MAIN_CONTENT = """
use std::env;
use std::fs;
use sets::SetTypes;

fn main() {
    let args: Vec<String> = env::args().collect();
    let input_path = &args[1];
    let output_path = &args[2];

    let json_str = fs::read_to_string(input_path).expect("failed to read input");
    let value: SetTypes = serde_json::from_str(&json_str).expect("failed to deserialize");
    let out = serde_json::to_string(&value).expect("failed to serialize");
    fs::write(output_path, out).expect("failed to write output");
}
"""


@pytest.fixture(scope="module")
def cli_binary() -> Path:
    generate(
        output_path=CRATE_DIR,
        rust_crate_name="sets",
        structs=[SetTypes, Point, TagA, TagB],
    )
    return create_cli_binary(CRATE_DIR, "sets", MAIN_CONTENT)


def _run(cli_binary: Path, instance: SetTypes) -> SetTypes:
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
        return msgspec.json.decode(rs_json.read_bytes(), type=SetTypes)


def test_set_scalars(cli_binary: Path) -> None:
    instance = SetTypes(
        ints={1, 2, 3},
        strs={"hello", "world"},
        colors={Color.RED, Color.BLUE},
        points={Point(0, 0)},
        tags={TagA(value=1)},
    )
    result = _run(cli_binary, instance)
    assert result.ints == instance.ints
    assert result.strs == instance.strs


def test_set_enum(cli_binary: Path) -> None:
    instance = SetTypes(
        ints={10},
        strs={"x"},
        colors={Color.RED, Color.BLUE, Color.GREEN},
        points={Point(1, 2)},
        tags={TagB(label="hi")},
    )
    result = _run(cli_binary, instance)
    assert result.colors == instance.colors


def test_set_object(cli_binary: Path) -> None:
    instance = SetTypes(
        ints={7},
        strs={"a"},
        colors={Color.RED},
        points={Point(0, 0), Point(1, 1), Point(2, 3)},
        tags={TagA(value=42)},
    )
    result = _run(cli_binary, instance)
    assert result.points == instance.points


def test_set_union(cli_binary: Path) -> None:
    instance = SetTypes(
        ints={0},
        strs={"z"},
        colors={Color.GREEN},
        points={Point(5, 5)},
        tags={TagA(value=1), TagB(label="hello")},
    )
    result = _run(cli_binary, instance)
    assert result.tags == instance.tags


def test_empty_sets(cli_binary: Path) -> None:
    instance = SetTypes(
        ints=set(),
        strs=set(),
        colors=set(),
        points=set(),
        tags=set(),
    )
    result = _run(cli_binary, instance)
    assert result == instance
