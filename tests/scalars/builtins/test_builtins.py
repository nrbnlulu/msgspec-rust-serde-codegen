"""Test case for builtin scalar types."""

from pathlib import Path

import httpx
import msgspec
import pytest

from msgspec_serde_codegen import generate
from tests.utils import ServerProcess, build_binary


class BuiltinTypes(msgspec.Struct):
    a_bool: bool
    a_int: int
    a_float: float
    a_str: str
    a_bytes: bytes
    a_none: None = None


TEST_DIR = Path(__file__).parent
SERVER_DIR = TEST_DIR / "server"
GENERATED_DIR = TEST_DIR / "generated"
BINARY_NAME = "builtins-server"


@pytest.fixture(scope="module")
def server_binary() -> Path:
    generate(
        output_path=GENERATED_DIR,
        rust_crate_name="builtins-types",
        structs=[BuiltinTypes],
    )
    return build_binary(SERVER_DIR, BINARY_NAME)


async def test_builtin_types(server_binary: Path, server_port: int) -> None:
    test_data = {
        "a_bool": True,
        "a_int": 42,
        "a_float": 3.14,
        "a_str": "hello",
        "a_bytes": [1, 2, 3, 4],
        "a_none": None,
    }

    with ServerProcess(server_binary, server_port) as server:
        async with httpx.AsyncClient(base_url=server.base_url) as client:
            response = await client.post("/test-case", json=test_data)

    assert response.status_code == 200
    assert response.json() == test_data
