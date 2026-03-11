import pytest

from tests.utils import find_free_port


@pytest.fixture
def server_port() -> int:
    return find_free_port()
