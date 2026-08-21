import os
import tempfile
import pytest
from backend.app.database import init_db

@pytest.fixture(autouse=True, scope="session")
def setup_session_db():
    # Use a temporary file for the SQLite database
    temp_db_fd, temp_db_path = tempfile.mkstemp(suffix=".db")
    os.close(temp_db_fd)
    
    # Force use of the temporary database path
    os.environ["DB_PATH"] = temp_db_path
    
    # Initialize the test database tables
    init_db()
    
    yield temp_db_path
    
    # Clean up the test database file
    try:
        os.remove(temp_db_path)
    except OSError:
        pass
