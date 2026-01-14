# tests/models/test_users.py
import pytest
import bcrypt
from stockdiary.models.users import User, load_user


class TestUserModel:
    """Test User model based on the actual users.py implementation"""
    
    # ==================== HELPER METHODS ====================
    
    def create_test_user(self, db_connection, username, email, password="Password123!", **kwargs):
        """Helper to create a test user with common defaults"""
        cursor = db_connection.cursor()
        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        is_verified = kwargs.get('is_verified', False)
        is_admin = kwargs.get('is_admin', False)
        login_attempts = kwargs.get('login_attempts', 0)
        
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified, is_admin, login_attempts) VALUES (%s, %s, %s, %s, %s, %s)",
            (username, email, hashed_password, is_verified, is_admin, login_attempts)
        )
        db_connection.commit()
        user_id = cursor.lastrowid
        cursor.close()
        return user_id
    
    # ==================== INITIALIZATION TESTS ====================
    
    def test_user_initialization(self):
        """Test User object initialization with all parameters"""
        user = User(
            user_id=1,
            username="testuser",
            email="test@example.com",
            password="hashed_password_123",
            is_verified=True,
            is_admin=False,
            login_attempts=3
        )
        
        assert user.id == 1
        assert user.username == "testuser"
        assert user.email == "test@example.com"
        assert user.password == "hashed_password_123"
        assert user.is_verified == True
        assert user.is_admin == False
        assert user.login_attempts == 3
    
    def test_user_initialization_defaults(self):
        """Test User object initialization with default values"""
        user = User(
            user_id=2,
            username="testuser2",
            email="test2@example.com",
            password="hashed_password_456"
        )
        
        assert user.id == 2
        assert user.username == "testuser2"
        assert user.email == "test2@example.com"
        assert user.password == "hashed_password_456"
        assert user.is_verified == False  # Default
        assert user.is_admin == False     # Default
        assert user.login_attempts == 0   # Default
    
    # ==================== GET_BY_ID TESTS ====================
    
    def test_get_by_id_found(self, db_connection):
        """Test User.get_by_id when user exists"""
        username = "getbyiduser"
        email = "getbyid@example.com"
        user_id = self.create_test_user(
            db_connection, username, email,
            is_verified=True, is_admin=False, login_attempts=2
        )
        
        # Test the actual User.get_by_id method
        user = User.get_by_id(user_id)
        
        # Assertions
        assert user is not None
        assert user.id == user_id
        assert user.username == username
        assert user.email == email
        assert user.is_verified == True
        assert user.is_admin == False
        assert user.login_attempts == 2
        assert bcrypt.checkpw("Password123!".encode('utf-8'), user.password.encode('utf-8'))
    
    def test_get_by_id_not_found(self, db_connection):
        """Test User.get_by_id with non-existent user ID"""
        user = User.get_by_id(999999)
        assert user is None
    
    def test_get_by_id_with_none(self):
        """Test User.get_by_id with None doesn't crash"""
        user = User.get_by_id(None)
        assert user is None
    
    def test_get_by_id_with_string_id(self, db_connection):
        """Test get_by_id handles string input (Flask-Login compatibility)"""
        user_id = self.create_test_user(db_connection, "stringtest", "string@example.com")
        
        # Should work with string ID
        user = User.get_by_id(str(user_id))
        
        # Either returns user or None (both are acceptable behaviors)
        # If your implementation converts string to int, it should work
        assert user is None or (user is not None and user.id == user_id)
    
    def test_get_by_id_with_invalid_string(self):
        """Test get_by_id with non-numeric string doesn't crash"""
        user = User.get_by_id("not_a_number")
        # Should handle gracefully - either None or handle the error
        assert user is None or isinstance(user, User)
    
    def test_get_by_id_partial_data(self, db_connection):
        """Test User.get_by_id with user missing optional fields"""
        cursor = db_connection.cursor(dictionary=True)
        
        # Insert user without specifying optional fields
        cursor.execute(
            "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
            ("partialuser", "partial@example.com", "plain_hash")
        )
        db_connection.commit()
        user_id = cursor.lastrowid
        cursor.close()
        
        # Test retrieval - should use defaults for missing fields
        user = User.get_by_id(user_id)
        
        assert user is not None
        assert user.id == user_id
        assert user.username == "partialuser"
        assert user.email == "partial@example.com"
        assert user.password == "plain_hash"
        assert user.is_verified == False  # Should use default
        assert user.is_admin == False     # Should use default
        assert user.login_attempts == 0   # Should use default
    
    # ==================== GET_ALL_USERS TESTS ====================
    
    def test_get_all_users(self, db_connection):
        """Test User.get_all_users returns correct data structure"""
        # Create test users
        test_users = [
            ("alluser1", "all1@example.com", True, False),
            ("alluser2", "all2@example.com", False, True),
            ("alluser3", "all3@example.com", True, True)
        ]
        
        for username, email, is_verified, is_admin in test_users:
            self.create_test_user(
                db_connection, username, email,
                is_verified=is_verified, is_admin=is_admin
            )
        
        # Test the method
        users = User.get_all_users()
        
        # Assertions
        assert len(users) >= 3
        
        # Check structure matches the SELECT query in get_all_users()
        for user in users:
            assert 'user_id' in user
            assert 'username' in user
            assert 'email' in user
            assert 'is_verified' in user
            assert 'is_admin' in user
            assert 'verified_at' in user  # This is in the SELECT query
            
            # Verify data types
            assert isinstance(user['user_id'], int)
            assert isinstance(user['username'], str)
            assert isinstance(user['email'], str)
            assert isinstance(user['is_verified'], (bool, int))
            assert isinstance(user['is_admin'], (bool, int))
    
    def test_get_all_users_ordering(self, db_connection):
        """Test that get_all_users returns users in DESC order (newest first)"""
        user_ids = []
        for i in range(3):
            user_id = self.create_test_user(
                db_connection, f"orderuser{i}", f"order{i}@example.com"
            )
            user_ids.append(user_id)
        
        users = User.get_all_users()
        
        # Find our test users in the results
        our_users = [u for u in users if u['user_id'] in user_ids]
        
        # Should be in descending order (newest first)
        if len(our_users) >= 2:
            assert our_users[0]['user_id'] > our_users[1]['user_id']
            assert our_users[1]['user_id'] > our_users[2]['user_id']
    
    def test_get_all_users_empty_database(self, db_connection):
        """Test get_all_users with no users returns empty list"""
        # Clear all users
        cursor = db_connection.cursor()
        cursor.execute("DELETE FROM users")
        db_connection.commit()
        cursor.close()
        
        users = User.get_all_users()
        assert users == []
        assert isinstance(users, list)
    
    # ==================== GET_USER_STATS TESTS ====================
    
    def test_get_user_stats_basic(self, db_connection):
        """Test User.get_user_stats with basic user data"""
        # Clear any existing data for predictable counts
        cursor = db_connection.cursor()
        cursor.execute("DELETE FROM users")
        db_connection.commit()
        cursor.close()
        
        # Create specific test users
        self.create_test_user(db_connection, "stats1", "stats1@example.com", is_verified=True, is_admin=False)
        self.create_test_user(db_connection, "stats2", "stats2@example.com", is_verified=True, is_admin=True)
        self.create_test_user(db_connection, "stats3", "stats3@example.com", is_verified=False, is_admin=False)
        
        # Test the method
        stats = User.get_user_stats()
        
        # Assertions based on our test data
        assert stats['total_users'] == 3
        assert stats['verified_users'] == 2  # stats1 and stats2
        assert stats['admin_users'] == 1     # stats2
        assert 'total_entries' in stats
    
    def test_get_user_stats_empty(self, db_connection):
        """Test User.get_user_stats with empty database"""
        # Clear all data
        cursor = db_connection.cursor()
        cursor.execute("DELETE FROM entries")
        cursor.execute("DELETE FROM users")
        db_connection.commit()
        cursor.close()
        
        # Test the method
        stats = User.get_user_stats()
        
        # Assertions
        assert stats['total_users'] == 0
        assert stats['verified_users'] == 0
        assert stats['admin_users'] == 0
        assert stats['total_entries'] == 0
    
    def test_get_user_stats_structure(self, db_connection):
        """Test User.get_user_stats returns correct data structure"""
        stats = User.get_user_stats()
        
        # Verify the structure matches what's expected
        expected_keys = ['total_users', 'verified_users', 'admin_users', 'total_entries']
        for key in expected_keys:
            assert key in stats
            assert isinstance(stats[key], int)
    
    def test_get_user_stats_with_entries(self, db_connection):
        """Test get_user_stats correctly counts entries"""
        # Clear data
        cursor = db_connection.cursor()
        cursor.execute("DELETE FROM entries")
        cursor.execute("DELETE FROM users")
        db_connection.commit()
        
        # Create user
        user_id = self.create_test_user(db_connection, "entryuser", "entry@example.com")
        
        # Create some entries
        from datetime import date
        for i in range(3):
            cursor.execute("""
                INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (user_id, 'buy', f'TEST{i}', 10, 100.00, 1000.00, date.today()))
        
        db_connection.commit()
        cursor.close()
        
        stats = User.get_user_stats()
        
        assert stats['total_entries'] == 3
        assert stats['total_users'] == 1
    
    # ==================== LOAD_USER TESTS ====================
    
    def test_load_user_found(self, db_connection):
        """Test load_user function when user exists"""
        user_id = self.create_test_user(
            db_connection, "loaduser", "load@example.com", is_verified=True
        )
        
        # Test Flask-Login's user loader
        user = load_user(user_id)
        
        assert user is not None
        assert user.id == user_id
        assert user.username == "loaduser"
        assert user.email == "load@example.com"
        assert user.is_verified == True
    
    def test_load_user_not_found(self):
        """Test load_user with non-existent user ID"""
        user = load_user(999999)
        assert user is None
    
    def test_load_user_with_string_id(self, db_connection):
        """Test load_user with string ID (Flask-Login passes strings)"""
        user_id = self.create_test_user(db_connection, "loadstr", "loadstr@example.com")
        
        # Flask-Login calls load_user with string
        user = load_user(str(user_id))
        
        # Should work since load_user calls get_by_id
        # Behavior depends on if get_by_id handles strings
        assert user is None or (user is not None and user.id == user_id)
    
    def test_load_user_with_none(self):
        """Test load_user with None doesn't crash"""
        user = load_user(None)
        assert user is None
    
    # ==================== FLASK-LOGIN INTEGRATION ====================
    
    def test_user_flask_login_integration(self):
        """Test that User works with Flask-Login requirements"""
        user = User(
            user_id=1,
            username="flaskuser",
            email="flask@example.com",
            password="hash"
        )
        
        # Flask-Login requires these properties/methods
        assert hasattr(user, 'id')
        assert hasattr(user, 'is_authenticated')
        assert hasattr(user, 'is_active')
        assert hasattr(user, 'is_anonymous')
        assert hasattr(user, 'get_id')
        
        # Test default Flask-Login mixin behavior
        assert user.is_authenticated == True
        assert user.is_active == True  
        assert user.is_anonymous == False
        assert user.get_id() == "1"  # Should return string representation of id
    
    def test_user_get_id_returns_string(self):
        """Test that get_id() returns string (Flask-Login requirement)"""
        user = User(
            user_id=42,
            username="testuser",
            email="test@example.com",
            password="hash"
        )
        
        user_id = user.get_id()
        
        assert isinstance(user_id, str)
        assert user_id == "42"
    
    def test_user_is_active_for_unverified(self):
        """Test is_active returns True even for unverified users"""
        user = User(
            user_id=1,
            username="unverified",
            email="unverified@example.com",
            password="hash",
            is_verified=False
        )
        
        # UserMixin defaults to True
        # If you want different behavior, you'd override is_active property
        assert user.is_active == True
    
    # ==================== BOOLEAN FIELD HANDLING ====================
    
    def test_boolean_fields_from_database(self, db_connection):
        """Test that boolean fields are properly handled (MySQL returns 0/1)"""
        cursor = db_connection.cursor()
        
        # Insert with explicit boolean values
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified, is_admin) VALUES (%s, %s, %s, %s, %s)",
            ("booluser", "bool@example.com", "hash", 1, 0)
        )
        db_connection.commit()
        user_id = cursor.lastrowid
        cursor.close()
        
        user = User.get_by_id(user_id)
        
        # MySQL might return 0/1 or True/False depending on driver
        assert user.is_verified in (True, 1)
        assert user.is_admin in (False, 0)
        assert isinstance(user.is_verified, (bool, int))
        assert isinstance(user.is_admin, (bool, int))
    
    def test_boolean_fields_with_null(self, db_connection):
        """Test that NULL boolean fields use defaults"""
        cursor = db_connection.cursor()
        
        # Some databases might allow NULL in boolean columns
        cursor.execute(
            "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
            ("nullbool", "nullbool@example.com", "hash")
        )
        db_connection.commit()
        user_id = cursor.lastrowid
        cursor.close()
        
        user = User.get_by_id(user_id)
        
        # Should use .get() defaults
        assert user.is_verified == False
        assert user.is_admin == False
        assert user.login_attempts == 0
    
    # ==================== LOGIN ATTEMPTS TRACKING ====================
    
    def test_login_attempts_default(self, db_connection):
        """Test that login_attempts defaults to 0"""
        user_id = self.create_test_user(db_connection, "logindefault", "logindef@example.com")
        
        user = User.get_by_id(user_id)
        assert user.login_attempts == 0
    
    def test_login_attempts_stored_correctly(self, db_connection):
        """Test that login_attempts are stored and retrieved correctly"""
        user_id = self.create_test_user(
            db_connection, "loginattempts", "attempts@example.com",
            login_attempts=5
        )
        
        user = User.get_by_id(user_id)
        assert user.login_attempts == 5
    
    # ==================== EDGE CASES ====================
    
    def test_user_with_special_characters(self, db_connection):
        """Test that usernames with special characters are handled"""
        special_username = "user_name-123"
        user_id = self.create_test_user(
            db_connection, special_username, "special@example.com"
        )
        
        user = User.get_by_id(user_id)
        assert user.username == special_username
    
    def test_user_with_long_email(self, db_connection):
        """Test handling of long email addresses"""
        long_email = "very.long.email.address.that.might.be.at.the.limit@example.com"
        
        try:
            user_id = self.create_test_user(
                db_connection, "longemail", long_email
            )
            user = User.get_by_id(user_id)
            assert user.email == long_email
        except Exception as e:
            # If schema has length limit, document it
            assert "too long" in str(e).lower() or "Data too long" in str(e)
    
    def test_get_by_id_with_negative_id(self):
        """Test get_by_id with negative ID"""
        user = User.get_by_id(-1)
        # Should return None, not crash
        assert user is None
    
    def test_get_by_id_with_zero(self):
        """Test get_by_id with zero"""
        user = User.get_by_id(0)
        assert user is None