"""Test case for PEP 695 type aliases (type Url = str, type UserId = int, …)."""

import enum
import subprocess
import tempfile
from pathlib import Path

import msgspec
import pytest

from msgspec_serde_codegen import CustomType, build_context, generate
from tests.utils import create_cli_binary

# ─── Type aliases ─────────────────────────────────────────────────────────────

type Url = str
type UserId = int
type Score = float


class Status(enum.Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"


type StatusAlias = Status


class Address(msgspec.Struct):
    street: str
    city: str


type AddressAlias = Address


class Profile(msgspec.Struct):
    url: Url
    user_id: UserId
    status: StatusAlias
    address: AddressAlias
    maybe_url: Url | None = None


# ─── Compile + run tests ──────────────────────────────────────────────────────

TEST_DIR = Path(__file__).parent
CRATE_DIR = TEST_DIR / "crate"

MAIN_CONTENT = """
use std::env;
use std::fs;
use type_aliases::Profile;

fn main() {
    let args: Vec<String> = env::args().collect();
    let input_path = &args[1];
    let output_path = &args[2];

    let json_str = fs::read_to_string(input_path).expect("failed to read input");
    let value: Profile = serde_json::from_str(&json_str).expect("failed to deserialize");
    let out = serde_json::to_string(&value).expect("failed to serialize");
    fs::write(output_path, out).expect("failed to write output");
}
"""


@pytest.fixture(scope="module")
def cli_binary() -> Path:
    generate(
        output_path=CRATE_DIR,
        rust_crate_name="type-aliases",
        structs=[Profile, Address, Status],
    )
    return create_cli_binary(CRATE_DIR, "type-aliases", MAIN_CONTENT)


def _run(cli_binary: Path, instance: Profile) -> Profile:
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
        return msgspec.json.decode(rs_json.read_bytes(), type=Profile)


def test_alias_scalar(cli_binary: Path) -> None:
    instance = Profile(
        url="https://example.com",
        user_id=42,
        status=Status.ACTIVE,
        address=Address(street="123 Main St", city="Springfield"),
    )
    result = _run(cli_binary, instance)
    assert result.url == instance.url
    assert result.user_id == instance.user_id


def test_alias_enum(cli_binary: Path) -> None:
    instance = Profile(
        url="https://example.com",
        user_id=1,
        status=Status.INACTIVE,
        address=Address(street="1 Elm St", city="Shelbyville"),
    )
    result = _run(cli_binary, instance)
    assert result.status == Status.INACTIVE


def test_alias_struct(cli_binary: Path) -> None:
    instance = Profile(
        url="https://example.com",
        user_id=7,
        status=Status.ACTIVE,
        address=Address(street="99 Oak Ave", city="Capital City"),
    )
    result = _run(cli_binary, instance)
    assert result.address == instance.address


def test_optional_alias(cli_binary: Path) -> None:
    instance = Profile(
        url="https://present.com",
        user_id=0,
        status=Status.ACTIVE,
        address=Address(street="0 Zero Ln", city="Nowhere"),
        maybe_url="https://maybe.com",
    )
    result = _run(cli_binary, instance)
    assert result.maybe_url == "https://maybe.com"

    instance_none = Profile(
        url="https://present.com",
        user_id=0,
        status=Status.ACTIVE,
        address=Address(street="0 Zero Ln", city="Nowhere"),
        maybe_url=None,
    )
    result_none = _run(cli_binary, instance_none)
    assert result_none.maybe_url is None


# ─── Unit tests for custom_types alias mapping ────────────────────────────────


def test_custom_type_alias_mapping() -> None:
    """A type alias used as a custom_types key maps to the custom Rust type."""
    type MyStr = str

    class Thing(msgspec.Struct):
        value: MyStr

    custom_types = {MyStr: CustomType(ty="my_crate::MyStr", use="my_crate")}
    ctx = build_context("test", [Thing], custom_types=custom_types)

    assert len(ctx.structs) == 1
    field = ctx.structs[0].fields[0]

    from msgspec_serde_codegen import CustomType as CT, rust_type

    assert isinstance(field.of_type, CT)
    assert field.of_type.ty == "my_crate::MyStr"


def test_alias_resolves_to_builtin_without_custom_types() -> None:
    """Without a custom_types entry, the alias resolves to its underlying type."""
    type Tag = str

    class Item(msgspec.Struct):
        tag: Tag

    ctx = build_context("test", [Item])
    field = ctx.structs[0].fields[0]

    from msgspec_serde_codegen import BuiltinType

    assert isinstance(field.of_type, BuiltinType)
    assert field.of_type.ty == "str"


def test_chained_alias_resolves() -> None:
    """Chained aliases (type A = B, type B = int) fully resolve."""
    type Inner = int
    type Outer = Inner

    class Data(msgspec.Struct):
        count: Outer

    ctx = build_context("test", [Data])
    field = ctx.structs[0].fields[0]

    from msgspec_serde_codegen import BuiltinType

    assert isinstance(field.of_type, BuiltinType)
    assert field.of_type.ty == "int"
