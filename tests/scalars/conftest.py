from pathlib import Path

import pytest

from tests.utils import create_cli_binary


@pytest.fixture
def cli_binary(
    generated_crate: Path, testcase_binary_name: str, main_content: str
) -> Path:
    """Build the CLI binary from fixtures provided by each test module."""
    return create_cli_binary(
        crate_path=generated_crate,
        binary_name=testcase_binary_name,
        main_content=main_content,
    )
