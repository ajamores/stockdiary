# tests/models/test_db.py - SIMPLIFIED WORKING VERSION
import pytest
import mysql.connector
from stockdiary.models.db import get_db_connection, init_database


class TestDatabase:
    """Test database connection and initialization"""

    def test_tables_exist(self, db_connection):
        """Basic test that all required tables exist"""
        cursor = db_connection.cursor()
        cursor.execute("SHOW TABLES")
        tables = [table[0] for table in cursor.fetchall()]
        cursor.close()
        
        expected_tables = ['users', 'entries', 'portfolio', 'password_resets']
        for table in expected_tables:
            assert table in tables, f"Table '{table}' should exist"

    def test_users_table_has_required_columns(self, db_connection):
        """Test users table has basic required columns"""
        cursor = db_connection.cursor()
        cursor.execute("DESCRIBE users")
        columns = [col[0] for col in cursor.fetchall()]
        cursor.close()
        
        # Check users table has required columns
        assert 'user_id' in columns
        assert 'username' in columns  
        assert 'email' in columns
        assert 'password' in columns
        assert 'is_verified' in columns
        assert 'is_admin' in columns
        assert 'login_attempts' in columns
        assert 'verified_at' in columns

    def test_passwords_reset_table_has_required_columns(self, db_connection):
        """Test users table has basic required columns"""
        cursor = db_connection.cursor()
        cursor.execute("DESCRIBE password_resets")
        columns = [col[0] for col in cursor.fetchall()]
        cursor.close()
        
        # Check password_resets table has required columns
        assert 'reset_id' in columns
        assert 'user_id' in columns
        assert 'token' in columns
        assert 'created_at' in columns
        assert 'expires_at' in columns
        assert 'used' in columns
        assert 'used_at' in columns

    def test_entries_table_has_required_columns(self, db_connection):
        """Test users table has basic required columns"""
        cursor = db_connection.cursor()
        cursor.execute("DESCRIBE entries")
        columns = [col[0] for col in cursor.fetchall()]
        cursor.close()
        
        # Check entries table has required columns
        assert 'entry_id' in columns
        assert 'user_id' in columns
        assert 'entry_type' in columns
        assert 'symbol' in columns
        assert 'quantity' in columns
        assert 'price' in columns
        assert 'amount' in columns
        assert 'entry_date' in columns
        assert 'created_at' in columns
        assert 'notes' in columns
        assert 'currency' in columns

    def test_portfolio_table_has_required_columns(self, db_connection):
        """Test portfolio table has basic required columns"""
        cursor = db_connection.cursor()
        cursor.execute("DESCRIBE portfolio")
        columns = [col[0] for col in cursor.fetchall()]
        cursor.close()
        
        # Check portfolio table has required columns
        assert 'portfolio_id' in columns
        assert 'user_id' in columns
        assert 'symbol' in columns
        assert 'quantity' in columns
        assert 'avg_price' in columns
        assert 'total_invested' in columns
        assert 'currency' in columns
        assert 'updated_at' in columns

    def test_foreign_key_relationships_work(self, db_connection):
        """Test that foreign key relationships are set up correctly"""
        cursor = db_connection.cursor()
        
        # Create a user
        cursor.execute(
            "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
            ("test_user", "test@example.com", "test_hash")
        )
        user_id = cursor.lastrowid
        
        # Try to create an entry for that user - should work
        cursor.execute("""
            INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (user_id, 'buy', 'TEST', 10, 100.00, 1000.00, '2024-01-01'))
        
        # Try to create an entry for non-existent user - should fail
        with pytest.raises(mysql.connector.Error):
            cursor.execute("""
                INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (999999, 'buy', 'TEST', 10, 100.00, 1000.00, '2024-01-01'))
        
        db_connection.rollback()  # Clean up
        cursor.close()

    def test_basic_connection_works(self, db_connection):
        """Test that basic database operations work"""
        cursor = db_connection.cursor()
        cursor.execute("SELECT 1")
        result = cursor.fetchone()
        cursor.close()
        assert result[0] == 1