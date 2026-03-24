"""Test case for PEP 695 generic structs (class Foo[T](msgspec.Struct))."""

import enum
import subprocess
import tempfile
from pathlib import Path
from typing import Union

import msgspec
import pytest

from msgspec_serde_codegen import (
    BuiltinType,
    GenericRefType,
    ObjectRefType,
    ObjectType,
    TypeVarRef,
    build_context,
    generate,
)
from tests.utils import create_cli_binary


# ─── Domain types ─────────────────────────────────────────────────────────────


class Coord(msgspec.Struct):
    lat: float
    lng: float


class Tag(msgspec.Struct, tag=True):
    label: str


class Score(msgspec.Struct, tag=True):
    value: int


# Generic struct with one type parameter
class WithMeta[T](msgspec.Struct):
    meta: str
    node: T


# Generic inheritance: derived passes T through to the base
class WithMetaAndId[T](WithMeta[T]):
    id: int


# Generic struct with two type parameters
class Pair[A, B](msgspec.Struct):
    first: A
    second: B


# Container using concrete generic instantiations
class Container(msgspec.Struct):
    coord_item: WithMeta[Coord]
    int_item: WithMeta[int]
    str_item: WithMeta[str]
    pair: Pair[int, str]
    optional_item: WithMeta[Coord] | None = None


# ─── Unit tests (no Rust compilation) ────────────────────────────────────────


def test_generic_struct_has_type_params() -> None:
    ctx = build_context("test", [WithMeta])
    wm = next(s for s in ctx.structs if s.name == "WithMeta")
    assert wm.type_params == ["T"]


def test_two_type_params() -> None:
    ctx = build_context("test", [Pair])
    pair = next(s for s in ctx.structs if s.name == "Pair")
    assert pair.type_params == ["A", "B"]


def test_typevar_field_becomes_typevarref() -> None:
    ctx = build_context("test", [WithMeta])
    wm = next(s for s in ctx.structs if s.name == "WithMeta")
    node_field = next(f for f in wm.fields if f.f_name == "node")
    assert isinstance(node_field.of_type, TypeVarRef)
    assert node_field.of_type.name == "T"


def test_concrete_generic_field_becomes_genericreftype() -> None:
    ctx = build_context("test", [Container, WithMeta, Coord])
    container = next(s for s in ctx.structs if s.name == "Container")
    coord_field = next(f for f in container.fields if f.f_name == "coord_item")
    assert isinstance(coord_field.of_type, GenericRefType)
    assert coord_field.of_type.name == "WithMeta"
    assert len(coord_field.of_type.type_args) == 1
    assert isinstance(coord_field.of_type.type_args[0], ObjectRefType)
    assert coord_field.of_type.type_args[0].name == "Coord"


def test_scalar_generic_arg() -> None:
    ctx = build_context("test", [Container, WithMeta, Coord])
    container = next(s for s in ctx.structs if s.name == "Container")
    int_field = next(f for f in container.fields if f.f_name == "int_item")
    assert isinstance(int_field.of_type, GenericRefType)
    assert isinstance(int_field.of_type.type_args[0], BuiltinType)
    assert int_field.of_type.type_args[0].ty == "int"


def test_generic_struct_auto_collected() -> None:
    """WithMeta should be in structs even if not passed explicitly."""
    ctx = build_context("test", [Container], )
    names = {s.name for s in ctx.structs}
    assert "WithMeta" in names
    assert "Coord" in names
    assert "Pair" in names


def test_generic_inheritance_flattened_field_passes_type_param() -> None:
    """The flattened base field of WithMetaAndId[T] must be WithMeta<T>, not bare WithMeta."""
    ctx = build_context("test", [WithMetaAndId, WithMeta])
    derived = next(s for s in ctx.structs if s.name == "WithMetaAndId")
    base_field = next(f for f in derived.fields if f.is_flattened)
    assert isinstance(base_field.of_type, GenericRefType)
    assert base_field.of_type.name == "WithMeta"
    assert len(base_field.of_type.type_args) == 1
    assert isinstance(base_field.of_type.type_args[0], TypeVarRef)
    assert base_field.of_type.type_args[0].name == "T"


def test_optional_generic_field() -> None:
    ctx = build_context("test", [Container, WithMeta, Coord])
    container = next(s for s in ctx.structs if s.name == "Container")
    opt_field = next(f for f in container.fields if f.f_name == "optional_item")
    assert isinstance(opt_field.of_type, GenericRefType)
    assert opt_field.of_type.is_optional is True


# ─── Compile + run tests ──────────────────────────────────────────────────────

TEST_DIR = Path(__file__).parent
CRATE_DIR = TEST_DIR / "crate"

MAIN_CONTENT = """
use std::env;
use std::fs;
use generics::Container;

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


@pytest.fixture(scope="module")
def cli_binary() -> Path:
    generate(
        output_path=CRATE_DIR,
        rust_crate_name="generics",
        structs=[Container, WithMeta, Pair, Coord],
    )
    return create_cli_binary(CRATE_DIR, "generics", MAIN_CONTENT)


def _run(cli_binary: Path, instance: Container) -> Container:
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
        return msgspec.json.decode(rs_json.read_bytes(), type=Container)


def test_generic_with_struct_arg(cli_binary: Path) -> None:
    instance = Container(
        coord_item=WithMeta(meta="gps", node=Coord(lat=1.0, lng=2.0)),
        int_item=WithMeta(meta="count", node=42),
        str_item=WithMeta(meta="name", node="hello"),
        pair=Pair(first=7, second="world"),
    )
    result = _run(cli_binary, instance)
    assert result.coord_item.node.lat == 1.0
    assert result.coord_item.node.lng == 2.0
    assert result.coord_item.meta == "gps"


def test_generic_with_scalar_arg(cli_binary: Path) -> None:
    instance = Container(
        coord_item=WithMeta(meta="x", node=Coord(lat=0.0, lng=0.0)),
        int_item=WithMeta(meta="n", node=99),
        str_item=WithMeta(meta="s", node="rustacean"),
        pair=Pair(first=1, second="two"),
    )
    result = _run(cli_binary, instance)
    assert result.int_item.node == 99
    assert result.str_item.node == "rustacean"


def test_two_param_generic(cli_binary: Path) -> None:
    instance = Container(
        coord_item=WithMeta(meta="p", node=Coord(lat=3.14, lng=2.71)),
        int_item=WithMeta(meta="i", node=0),
        str_item=WithMeta(meta="s", node=""),
        pair=Pair(first=100, second="pair-value"),
    )
    result = _run(cli_binary, instance)
    assert result.pair.first == 100
    assert result.pair.second == "pair-value"


def test_optional_generic(cli_binary: Path) -> None:
    instance = Container(
        coord_item=WithMeta(meta="p", node=Coord(lat=0.0, lng=0.0)),
        int_item=WithMeta(meta="i", node=0),
        str_item=WithMeta(meta="s", node=""),
        pair=Pair(first=1, second="x"),
        optional_item=WithMeta(meta="opt", node=Coord(lat=5.0, lng=6.0)),
    )
    result = _run(cli_binary, instance)
    assert result.optional_item is not None
    assert result.optional_item.node.lat == 5.0

    instance_none = Container(
        coord_item=WithMeta(meta="p", node=Coord(lat=0.0, lng=0.0)),
        int_item=WithMeta(meta="i", node=0),
        str_item=WithMeta(meta="s", node=""),
        pair=Pair(first=1, second="x"),
        optional_item=None,
    )
    result_none = _run(cli_binary, instance_none)
    assert result_none.optional_item is None
