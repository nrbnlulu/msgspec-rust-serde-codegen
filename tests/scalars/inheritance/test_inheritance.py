"""Test case for inheritance types."""

import subprocess
from pathlib import Path

import httpx
import msgspec
import pytest

from msgspec_serde_codegen import generate


class Base(msgspec.Struct):
    """Base struct."""

    a: int


class Derived(Base):
    """Derived struct."""

    b: str


class InheritanceTypes(msgspec.Struct):
    """Test struct with inheritance."""

    base: Base
    derived: Derived


@pytest.fixture
def testcase_crate_path() -> Path:
    """Path to the generated Rust crate."""
    return Path(__file__).parent / "crate"


@pytest.fixture
def testcase_binary_name() -> str:
    """Name of the binary to run."""
    return "inheritance-server"


@pytest.fixture
def generated_crate(testcase_crate_path: Path) -> Path:
    """Generate the Rust crate from msgspec structs."""
    generate(
        output_path=testcase_crate_path,
        rust_crate_name="inheritance-types",
        structs=[InheritanceTypes, Base, Derived],
    )
    return testcase_crate_path


@pytest.fixture
def server_binary(generated_crate: Path, server_port: int) -> Path:
    """Build the server binary."""
    # Create main.rs
    main_content = f"""
use axum::{{
    extract::Json,
    http::StatusCode,
    routing::{{get, post}},
    Router,
}};
use inheritance_server::{{InheritanceTypes, Base, Derived}};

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

async fn test_case(Json(payload): Json<InheritanceTypes>) -> Json<InheritanceTypes> {{
    Json(payload)
}}
"""
    (generated_crate / "src" / "main.rs").write_text(main_content)

    # Create Cargo.toml - the generated lib is in the same crate
    cargo_content = """
[package]
name = "inheritance-server"
version = "0.1.0"
edition = "2021"

[[bin]]
name = "inheritance-server"
path = "src/main.rs"

[dependencies]
axum = "0.7"
tokio = { version = "1", features = ["full"] }
serde = { version = "1.0", features = ["derive"] }
"""
    (generated_crate / "Cargo.toml").write_text(cargo_content)

    # Build
    build_result = subprocess.run(
        ["cargo", "build", "--bin", "inheritance-server"],
        cwd=generated_crate,
        capture_output=True,
        text=True,
    )
    if build_result.returncode != 0:
        raise RuntimeError(f"Build failed:\n{build_result.stderr}")

    return generated_crate / "target" / "debug" / "inheritance-server"


@pytest.mark.asyncio
async def test_inheritance_types(server_binary: Path, server_port: int) -> None:
    """Test that inheritance types are correctly serialized and deserialized."""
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
            "base": {"a": 42},
            "derived": {"a": 100, "b": "hello"},
        }

        async with httpx.AsyncClient(base_url=base_url) as client:
            response = await client.post("/test-case", json=test_data)

        assert response.status_code == 200
        result = response.json()
        assert result == test_data
    finally:
        process.terminate()
        process.wait()
