import pytest
from anvil.tables import app_tables
import anvil.users


@pytest.fixture
def logged_in_user():
    user = app_tables.users.add_row(email="test-user@example.com", enabled=True)
    anvil.users.force_login(user)
    yield user
    anvil.users.logout()
