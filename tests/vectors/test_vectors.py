"""Test case for list/vector types (builtins, enums, inheritance)."""

import enum
from pathlib import Path

import httpx
import msgspec
import pytest

from msgspec_serde_codegen import generate
from tests.utils import ServerProcess, build_binary


class Color(enum.Enum):
    RED = "red"
    BLUE = "blue"


class Base(msgspec.Struct):
    x: int


class Derived(Base):
    y: str


class VectorTypes(msgspec.Struct):
    # vectors of builtins
    ints: list[int]
    strs: list[str]
    # vectors of enums
    colors: list[Color]
    # vectors of structs (with inheritance)
    items: list[Derived]


TEST_DIR = Path(__file__).parent
SERVER_DIR = TEST_DIR / "server"
GENERATED_DIR = TEST_DIR / "generated"
BINARY_NAME = "vectors-server"


@pytest.fixture(scope="module")
def server_binary() -> Path:
    generate(
        output_path=GENERATED_DIR,
        rust_crate_name="vectors-types",
        structs=[VectorTypes],
    )
    return build_binary(SERVER_DIR, BINARY_NAME)


async def test_vector_types(server_binary: Path, server_port: int) -> None:
    test_data = {
        "ints": [1, 2, 3],
        "strs": ["a", "b", "c"],
        "colors": ["red", "blue", "red"],
        "items": [{"x": 1, "y": "hello"}, {"x": 2, "y": "world"}],
    }

    with ServerProcess(server_binary, server_port) as server:
        async with httpx.AsyncClient(base_url=server.base_url) as client:
            response = await client.post("/test-case", json=test_data)

    assert response.status_code == 200
    assert response.json() == test_data


async def test_empty_vectors(server_binary: Path, server_port: int) -> None:
    test_data = {"ints": [], "strs": [], "colors": [], "items": []}

    with ServerProcess(server_binary, server_port) as server:
        async with httpx.AsyncClient(base_url=server.base_url) as client:
            response = await client.post("/test-case", json=test_data)

    assert response.status_code == 200
    assert response.json() == test_data
