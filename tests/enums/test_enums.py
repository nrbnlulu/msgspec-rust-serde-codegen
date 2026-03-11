"""Test case for enum types."""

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
    GREEN = "green"


class Status(enum.IntEnum):
    PENDING = 1
    DONE = 2
    FAILED = 3


class WithEnums(msgspec.Struct):
    color: Color
    status: Status


TEST_DIR = Path(__file__).parent
SERVER_DIR = TEST_DIR / "server"
GENERATED_DIR = TEST_DIR / "generated"
BINARY_NAME = "enums-server"


@pytest.fixture(scope="module")
def server_binary() -> Path:
    generate(
        output_path=GENERATED_DIR,
        rust_crate_name="enums-types",
        structs=[WithEnums],
    )
    return build_binary(SERVER_DIR, BINARY_NAME)


async def test_enum_types(server_binary: Path, server_port: int) -> None:
    test_data = {"color": "red", "status": 1}

    with ServerProcess(server_binary, server_port) as server:
        async with httpx.AsyncClient(base_url=server.base_url) as client:
            response = await client.post("/test-case", json=test_data)

    assert response.status_code == 200
    assert response.json() == test_data


async def test_all_enum_variants(server_binary: Path, server_port: int) -> None:
    for color, status in [("red", 1), ("blue", 2), ("green", 3)]:
        test_data = {"color": color, "status": status}
        with ServerProcess(server_binary, server_port) as server:
            async with httpx.AsyncClient(base_url=server.base_url) as client:
                response = await client.post("/test-case", json=test_data)
        assert response.status_code == 200
        assert response.json() == test_data
