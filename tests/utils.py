import socket
import subprocess
import time
from pathlib import Path

import httpx


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return s.getsockname()[1]


def build_binary(crate_path: Path, binary_name: str) -> Path:
    result = subprocess.run(
        ["cargo", "build", "--bin", binary_name],
        cwd=crate_path,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"cargo build failed:\n{result.stderr}")
    return crate_path / "target" / "debug" / binary_name


def create_server_binary(
    crate_path: Path,
    binary_name: str,
    main_content: str,
    cargo_deps: str | None = None,
) -> Path:
    """Create and build a server binary with custom main.rs and Cargo.toml.

    Args:
        crate_path: Path to the crate directory.
        binary_name: Name of the binary (package name and binary name).
        main_content: Content for src/main.rs.
        cargo_deps: Additional dependencies to add to Cargo.toml. If None, uses defaults.

    Returns:
        Path to the built binary.
    """
    if cargo_deps is None:
        cargo_deps = """
axum = "0.7"
tokio = { version = "1", features = ["full"] }
serde = { version = "1.0", features = ["derive"] }
serde_repr = "0.1"
"""
    # Create main.rs
    (crate_path / "src" / "main.rs").write_text(main_content)

    # Create Cargo.toml
    cargo_content = f"""
[package]
name = "{binary_name}"
version = "0.1.0"
edition = "2021"

[[bin]]
name = "{binary_name}"
path = "src/main.rs"

[dependencies]
{cargo_deps}
"""
    (crate_path / "Cargo.toml").write_text(cargo_content)

    # Build
    return build_binary(crate_path, binary_name)


class ServerProcess:
    """Manages a running Rust test server binary."""

    def __init__(self, binary_path: Path, port: int):
        self.binary_path = binary_path
        self.port = port
        self.process: subprocess.Popen | None = None
        self.base_url = f"http://127.0.0.1:{port}"

    def start(self) -> None:
        self.process = subprocess.Popen(
            [str(self.binary_path), str(self.port)],
        )

    def wait_for_health(
        self, timeout: float = 30.0, poll_interval: float = 0.2
    ) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                r = httpx.get(f"{self.base_url}/health")
                if r.status_code == 200:
                    return
            except httpx.ConnectError:
                pass
            time.sleep(poll_interval)
        raise TimeoutError(f"Server at {self.base_url} did not start within {timeout}s")

    def stop(self) -> None:
        if self.process:
            self.process.terminate()
            self.process.wait()
            self.process = None

    def __enter__(self) -> "ServerProcess":
        self.start()
        self.wait_for_health()
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()
