# tests/test_conftest.py
"""
Test that conftest.py fixtures work properly
"""
import pytest
from stockdiary.config import config


def test_testing_config_loaded(use_testing_config):
    """Test that testing config is loaded"""
    print("\n=== Testing Config Check ===")
    print(f"Config being used: {config['default']}")
    print(f"DB_HOST: {config['default'].DB_HOST}")
    print(f"DB_USER: {config['default'].DB_USER}")
    print(f"DB_NAME: {config['default'].DB_NAME}")
    print(f"DB_PASSWORD: {'***' if config['default'].DB_PASSWORD else '(empty)'}")
    
    assert config['default'] == config['testing']
    assert config['default'].DB_NAME == 'test_stock_diary'
    print("✅ Testing config loaded correctly!")


def test_database_created(test_database):
    """Test that test database was created"""
    import mysql.connector
    
    print("\n=== Database Creation Check ===")
    
    # Connect and check if database exists
    db = mysql.connector.connect(
        host=config['testing'].DB_HOST,
        user=config['testing'].DB_USER,
        password=config['testing'].DB_PASSWORD
    )
    
    cursor = db.cursor()
    cursor.execute("SHOW DATABASES LIKE 'test_stock_diary'")
    result = cursor.fetchone()
    cursor.close()
    db.close()
    
    print(f"Database 'test_stock_diary' exists: {result is not None}")
    assert result is not None
    print("✅ Test database exists!")


def test_tables_initialized(initialized_database):
    """Test that tables were created"""
    import mysql.connector
    
    print("\n=== Tables Initialization Check ===")
    
    # Connect to test database
    db = mysql.connector.connect(
        host=config['testing'].DB_HOST,
        user=config['testing'].DB_USER,
        password=config['testing'].DB_PASSWORD,
        database=config['testing'].DB_NAME
    )
    
    cursor = db.cursor()
    
    # Check each table
    expected_tables = ['users', 'password_resets', 'entries', 'portfolio']
    
    for table_name in expected_tables:
        cursor.execute(f"SHOW TABLES LIKE '{table_name}'")
        result = cursor.fetchone()
        print(f"Table '{table_name}' exists: {result is not None}")
        assert result is not None, f"Table '{table_name}' not found!"
    
    cursor.close()
    db.close()
    
    print("✅ All tables created successfully!")


def test_db_connection_fixture(db_connection):
    """Test that db_connection fixture works"""
    print("\n=== Database Connection Fixture Check ===")
    
    assert db_connection is not None
    print(f"Connection type: {type(db_connection)}")
    
    # Try a simple query
    cursor = db_connection.cursor()
    cursor.execute("SELECT 1 as test")
    result = cursor.fetchone()
    cursor.close()
    
    print(f"Test query result: {result}")
    assert result is not None
    print("✅ db_connection fixture works!")


def test_app_fixture(app):
    """Test that Flask app fixture works"""
    print("\n=== Flask App Fixture Check ===")
    
    assert app is not None
    assert app.config['TESTING'] is True
    assert app.config['WTF_CSRF_ENABLED'] is False
    
    print(f"App name: {app.name}")
    print(f"Testing mode: {app.config['TESTING']}")
    print(f"CSRF enabled: {app.config['WTF_CSRF_ENABLED']}")
    print("✅ Flask app fixture works!")


def test_client_fixture(client):
    """Test that test client fixture works"""
    print("\n=== Test Client Fixture Check ===")
    
    assert client is not None
    
    # Try a simple request
    response = client.get('/')
    print(f"Response status: {response.status_code}")
    
    # Should get some response (might be 200, 302, 404, etc.)
    assert response.status_code in [200, 302, 404]
    print("✅ Test client fixture works!")


def test_can_insert_user(db_connection):
    """Test that we can insert data into users table"""
    print("\n=== User Insertion Test ===")
    
    import bcrypt
    
    cursor = db_connection.cursor()
    
    # Try to insert a test user
    hashed = bcrypt.hashpw('TestPassword123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    try:
        cursor.execute("""
            INSERT INTO users (username, email, password, is_verified)
            VALUES (%s, %s, %s, %s)
        """, ('testuser', 'test@example.com', hashed, 1))
        
        db_connection.commit()
        user_id = cursor.lastrowid
        
        print(f"User inserted with ID: {user_id}")
        
        # Verify the user was inserted
        cursor.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
        user = cursor.fetchone()
        
        print(f"User retrieved: {user}")
        assert user is not None
        
        print("✅ Can insert and retrieve users!")
        
    finally:
        cursor.close()