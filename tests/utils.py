import subprocess
from pathlib import Path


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


def create_cli_binary(
    crate_path: Path,
    binary_name: str,
    main_content: str,
    cargo_deps: str | None = None,
) -> Path:
    """Create and build a CLI binary with custom main.rs and Cargo.toml.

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
serde = { version = "1.0", features = ["derive"] }
serde_json = "1.0"
serde_repr = "0.1"
"""
    (crate_path / "src" / "main.rs").write_text(main_content)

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

    return build_binary(crate_path, binary_name)
