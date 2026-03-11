"""Test case for vector types (lists of builtins, enums, inheritance)."""

import enum
import subprocess
from pathlib import Path

import httpx
import msgspec
import pytest

from msgspec_serde_codegen import generate
from tests.utils import create_server_binary


class Color(enum.Enum):
    """String enum test."""

    RED = "red"
    BLUE = "blue"


class Base(msgspec.Struct):
    """Base struct."""

    a: int


class Derived(Base):
    """Derived struct."""

    b: str


class VectorTypes(msgspec.Struct):
    """Test struct with vector types."""

    ints: list[int]
    floats: list[float]
    strings: list[str]
    bools: list[bool]
    colors: list[Color]
    bases: list[Base]
    deriveds: list[Derived]


@pytest.fixture
def testcase_crate_path() -> Path:
    """Path to the generated Rust crate."""
    return Path(__file__).parent / "crate"


@pytest.fixture
def testcase_binary_name() -> str:
    """Name of the binary to run."""
    return "vectors-server"


@pytest.fixture
def generated_crate(testcase_crate_path: Path) -> Path:
    """Generate the Rust crate from msgspec structs."""
    generate(
        output_path=testcase_crate_path,
        rust_crate_name="vectors-types",
        structs=[VectorTypes, Color, Base, Derived],
    )
    return testcase_crate_path


@pytest.fixture
def server_binary(generated_crate: Path, server_port: int) -> Path:
    """Build the server binary."""
    main_content = f"""
use axum::{{
    extract::Json,
    http::StatusCode,
    routing::{{get, post}},
    Router,
}};
use vectors_server::{{VectorTypes, Color, Base, Derived}};

#[tokio::main]
async fn main() {{
    let app = Router::new()
        .route("/health", get(health))
        .route("/test-case", post(test_case));

    let listener = tokio::net::TcpListener::bind("127.0.0.1:{server_port}").await.unwrap();
    axum::serve(listener, app).await.unwrap();
}}

async fn health() -> StatusCode {{
    StatusCode::OK
}}

async fn test_case(Json(payload): Json<VectorTypes>) -> Json<VectorTypes> {{
    Json(payload)
}}
"""
    return create_server_binary(
        crate_path=generated_crate,
        binary_name="vectors-server",
        main_content=main_content,
    )


@pytest.mark.asyncio
async def test_vector_types(server_binary: Path, server_port: int) -> None:
    """Test that vector types are correctly serialized and deserialized."""
    import time

    base_url = f"http://127.0.0.1:{server_port}"

    # Start server
    process = subprocess.Popen([str(server_binary)])
    try:
        # Wait for health
        start_time = time.time()
        while time.time() - start_time < 30:
            try:
                response = httpx.get(f"{base_url}/health")
                if response.status_code == 200:
                    break
            except httpx.ConnectError:
                pass
            time.sleep(0.5)
        else:
            raise TimeoutError("Server did not become healthy")

        test_data = {
            "ints": [1, 2, 3],
            "floats": [1.1, 2.2, 3.3],
            "strings": ["a", "b", "c"],
            "bools": [True, False, True],
            "colors": ["red", "blue", "red"],
            "bases": [{"a": 1}, {"a": 2}],
            "deriveds": [
                {"a": 10, "b": "hello"},
                {"a": 20, "b": "world"},
            ],
        }

        async with httpx.AsyncClient(base_url=base_url) as client:
            response = await client.post("/test-case", json=test_data)

        assert response.status_code == 200
        result = response.json()
        assert result == test_data
    finally:
        process.terminate()
        process.wait()
