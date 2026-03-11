"""Test case for struct inheritance (serde flatten)."""

from pathlib import Path

import httpx
import msgspec
import pytest

from msgspec_serde_codegen import generate
from tests.utils import ServerProcess, build_binary


class Base(msgspec.Struct):
    a: int
    label: str


class Derived(Base):
    b: str
    value: float


TEST_DIR = Path(__file__).parent
SERVER_DIR = TEST_DIR / "server"
GENERATED_DIR = TEST_DIR / "generated"
BINARY_NAME = "inheritance-server"


@pytest.fixture(scope="module")
def server_binary() -> Path:
    generate(
        output_path=GENERATED_DIR,
        rust_crate_name="inheritance-types",
        structs=[Derived],
    )
    return build_binary(SERVER_DIR, BINARY_NAME)


async def test_inheritance(server_binary: Path, server_port: int) -> None:
    # JSON is flat because serde(flatten) merges base fields
    test_data = {"a": 1, "label": "hello", "b": "world", "value": 2.5}

    with ServerProcess(server_binary, server_port) as server:
        async with httpx.AsyncClient(base_url=server.base_url) as client:
            response = await client.post("/test-case", json=test_data)

    assert response.status_code == 200
    assert response.json() == test_data
