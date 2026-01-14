import pytest
import mysql.connector
from stockdiary.config import config

import os

# Set FLASK_ENV for ALL tests
os.environ['FLASK_ENV'] = 'testing'

@pytest.fixture(scope='session', autouse=True)
def use_testing_config():
    """
    Assistant that makes ALL code use testing config during tests.
    Runs automatically before every test.
    """
    original_config = config['default']
    config['default'] = config['testing']
    yield
    config['default'] = original_config

@pytest.fixture(scope='session')
def test_database():
    """
    Assistant that creates the test database once for all tests.
    """
    print("\n Creating test database...")
    print(f"Using config: host={config['testing'].DB_HOST}, user={config['testing'].DB_USER}, db={config['testing'].DB_NAME}")
    
    # Connect to MySQL server (no specific database)
    db = mysql.connector.connect(
        host=config['testing'].DB_HOST,
        user=config['testing'].DB_USER,
        password=config['testing'].DB_PASSWORD
    )
    
    cursor = db.cursor()
    
    # Drop database if it exists (clean start)
    cursor.execute(f"DROP DATABASE IF EXISTS {config['testing'].DB_NAME}")
    
    # Create fresh test database
    cursor.execute(f"CREATE DATABASE {config['testing'].DB_NAME}")
    
    db.commit()
    cursor.close()
    db.close()
    
    print(f"✅ Test database '{config['testing'].DB_NAME}' created!")
    
    yield
    
    # Cleanup after all tests
    print("\n Dropping test database...")
    db = mysql.connector.connect(
        host=config['testing'].DB_HOST,
        user=config['testing'].DB_USER,
        password=config['testing'].DB_PASSWORD
    )
    cursor = db.cursor()
    cursor.execute(f"DROP DATABASE IF EXISTS {config['testing'].DB_NAME}")
    db.commit()
    cursor.close()
    db.close()

@pytest.fixture(scope='session')
def initialized_database(test_database):
    """
    Assistant that creates all tables in the test database.
    """
    print("\n🔧 Creating tables...")
    
    from stockdiary.models.db import init_database
    init_database('testing')
    
    print("✅ Tables created!")

@pytest.fixture(scope='session')
def app(initialized_database):
    """
    Create Flask app for testing.
    """
    from stockdiary import create_app
    
    app = create_app('testing')
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False  # Disable CSRF for testing
    
    return app

@pytest.fixture
def client(app):
    """
    Create test client for making HTTP requests.
    """
    return app.test_client()

@pytest.fixture
def runner(app):
    """
    Create CLI runner for testing commands.
    """
    return app.test_cli_runner()

@pytest.fixture
def db_connection(initialized_database):
    """
    Get a fresh database connection for each test.
    Cleans up after each test.
    """
    from stockdiary.models.db import get_db_connection
    
    db = get_db_connection('testing')
    db.autocommit = True  # <-- ADD THIS LINE
    yield db
    
    # Cleanup: Delete all data after test
    cursor = db.cursor()
    cursor.execute("SET FOREIGN_KEY_CHECKS = 0")  # Temporarily disable foreign keys
    cursor.execute("DELETE FROM password_resets")
    cursor.execute("DELETE FROM entries")
    cursor.execute("DELETE FROM portfolio")
    cursor.execute("DELETE FROM users")
    cursor.execute("SET FOREIGN_KEY_CHECKS = 1")  # Re-enable foreign keys
    db.commit()
    cursor.close()
    db.close()

# NEW: Mock database for form tests
@pytest.fixture(autouse=True)
def mock_db_for_form_tests(monkeypatch):
    """
    Mock database connections for form tests to prevent actual DB calls.
    This runs automatically but only affects form tests.
    """
    import inspect
    # Check if we're in a form test file
    frame = inspect.currentframe()
    while frame:
        if 'test_auth_forms' in str(frame.f_code.co_filename):
            # Mock the database connection
            class MockCursor:
                def execute(self, *args, **kwargs):
                    return None
                def fetchone(self):
                    return None  # Always return "not found" for form validation
                def close(self):
                    pass
            
            class MockDB:
                def cursor(self):
                    return MockCursor()
                def close(self):
                    pass
                def is_connected(self):
                    return True
            
            def mock_get_db_connection(*args, **kwargs):
                return MockDB()
            
            monkeypatch.setattr('stockdiary.models.db.get_db_connection', mock_get_db_connection)
            monkeypatch.setattr('stockdiary.forms.auth.get_db_connection', mock_get_db_connection)
            break
        frame = frame.f_back