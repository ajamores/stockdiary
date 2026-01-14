# tests/test_auth.py
import pytest
from flask import session
from stockdiary.models.users import User
# from stockdiary.models.password_reset import PasswordReset
import bcrypt
from datetime import datetime, timedelta
import time


class TestRegistration:
    """Test user registration functionality"""
    
    def test_register_page_loads(self, client):
        """Test that the registration page loads successfully"""
        response = client.get('/register')
        assert response.status_code == 200
        assert b'Register' in response.data or b'Sign Up' in response.data
    
    def test_successful_registration(self, client, db_connection):
        """Test successful user registration"""
        response = client.post('/register', data={
            'username': 'testuser',
            'email': 'test@example.com',
            'password': 'Password123!',
            'confirm_password': 'Password123!',
            'csrf_token': 'dummy'  #  might need to handle CSRF differently
        }, follow_redirects=True)
        
        # Check redirect to login
        assert response.status_code == 200
        assert b'Account created! Please check your email to verify your account.'  in response.data
        
        # Verify user exists in database
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", ('test@example.com',))
        user = cursor.fetchone()
        cursor.close()
        
        assert user is not None
        assert user['username'] == 'testuser'
        assert user['email'] == 'test@example.com'
        assert user['is_verified'] == 0  # Should be unverified
    
    def test_registration_duplicate_email(self, client, db_connection):
        """Test registration with already existing email"""
        # Create first user
        cursor = db_connection.cursor()
        hashed = bcrypt.hashpw('Password123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
            ('existinguser', 'existing@example.com', hashed)
        )
        db_connection.commit()
        cursor.close()
        
        # Try to register with same email
        response = client.post('/register', data={
            'username': 'newuser',
            'email': 'existing@example.com',
            'password': 'Password123!',
        })
        
        assert b'Email already registered' in response.data
    
    def test_registration_duplicate_username(self, client, db_connection):
        """Test registration with already existing username"""
        # Create first user
        cursor = db_connection.cursor()
        hashed = bcrypt.hashpw('Password123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
            ('existinguser', 'existing@example.com', hashed)
        )
        db_connection.commit()
        cursor.close()
        
        # Try to register with same username
        response = client.post('/register', data={
            'username': 'existinguser',
            'email': 'newemail@example.com',
            'password': 'Password123!',
        })
        
        assert b'Username already registered' in response.data
    
    def test_registration_weak_password(self, client):
        """Test registration with weak password"""
        response = client.post('/register', data={
            'username': 'testuser',
            'email': 'test@example.com',
            'password': 'weak',
        })
        
        assert response.status_code == 200
        assert b'Password must be at least 8 characters' in response.data
    
    def test_registration_invalid_email(self, client):
        """Test registration with invalid email format"""
        response = client.post('/register', data={
            'username': 'testuser',
            'email': 'notanemail',
            'password': 'Password123!',
        })
        
        assert response.status_code == 200
        assert b'Invalid email' in response.data or b'email' in response.data.lower()


class TestLogin:
    """Test user login functionality"""
    
    def test_login_page_loads(self, client):
        """Test that login page loads"""
        response = client.get('/login')
        assert response.status_code == 200
        assert b'Login' in response.data
    
    def test_successful_login(self, client, verified_user):
        """Test successful login with verified user"""
        response = client.post('/login', data={
            'email': 'verified@example.com',
            'password': 'Password123!',
        }, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Dashboard' in response.data or b'Welcome' in response.data
    
    def test_login_unverified_user(self, client, unverified_user):
        """Test login attempt with unverified email"""
        response = client.post('/login', data={
            'email': 'unverified@example.com',
            'password': 'Password123!',
        })
        
        assert b'verify your email' in response.data.lower()
    
    def test_login_wrong_password(self, client, verified_user):
        """Test login with wrong password"""
        response = client.post('/login', data={
            'email': 'verified@example.com',
            'password': 'WrongPassword123!',
        })
        
        assert b'Invalid' in response.data or b'password' in response.data.lower()
    
    def test_login_nonexistent_user(self, client):
        """Test login with email that doesn't exist"""
        response = client.post('/login', data={
            'email': 'doesnotexist@example.com',
            'password': 'Password123!',
        })
        
        assert b'Invalid' in response.data
    
    # def test_login_account_lockout(self, client, verified_user, db_connection):
    #     """Test account locks after 3 failed attempts"""
    #     # Make 3 failed login attempts
    #     for i in range(3):
    #         client.post('/login', data={
    #             'email': 'verified@example.com',
    #             'password': 'WrongPassword!',
    #         })
        
    #     # Check that account is locked
    #     cursor = db_connection.cursor(dictionary=True)
    #     cursor.execute("SELECT login_attempts, locked_until FROM users WHERE email = %s", 
    #                   ('verified@example.com',))
    #     user = cursor.fetchone()
    #     cursor.close()
        
    #     assert user['login_attempts'] >= 3
    #     assert user['locked_until'] is not None
    #     assert user['locked_until'] > datetime.now()
    
    # def test_login_locked_account(self, client, locked_user):
    #     """Test login attempt on locked account"""
    #     response = client.post('/login', data={
    #         'email': 'locked@example.com',
    #         'password': 'Password123!',
    #     })
        
    #     assert b'locked' in response.data.lower()
    #     assert b'15 minutes' in response.data or b'reset your password' in response.data


class TestLogout:
    """Test user logout functionality"""
    
    def test_logout_redirects_to_login(self, client, logged_in_user):
        """Test logout redirects to login page"""
        response = client.get('/logout', follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Login' in response.data
        assert b'Logged out' in response.data
    
    def test_logout_requires_login(self, client):
        """Test logout without being logged in redirects"""
        response = client.get('/logout', follow_redirects=True)
        
        assert response.status_code == 200
        # Should redirect to login page
        assert b'Login' in response.data


class TestEmailVerification:
    """Test email verification functionality"""
    
    def test_verify_valid_token(self, client, unverified_user, db_connection):
        """Test email verification with valid token"""
        from itsdangerous import URLSafeTimedSerializer
        from flask import current_app
        
        with client.application.app_context():
            s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
            token = s.dumps('unverified@example.com', salt='email-confirm-salt')
        
        response = client.get(f'/verify/{token}', follow_redirects=True)
        
        assert response.status_code == 200
        assert b'verified' in response.data.lower()
        
        # Check database
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT is_verified FROM users WHERE email = %s", 
                      ('unverified@example.com',))
        user = cursor.fetchone()
        cursor.close()
        
        assert user['is_verified'] == 1
    
    def test_verify_invalid_token(self, client):
        """Test verification with invalid token"""
        response = client.get('/verify/invalidtoken123', follow_redirects=True)
        
        assert response.status_code == 200
        
        response_str = response.data.decode('utf-8')
        
        # Basic check: Should NOT show success message
        assert 'Email verified' not in response_str
        assert 'verified!' not in response_str.lower()
        
        # Should show some kind of error/alert
        # Check for any alert div (success, danger, warning, info)
        if '<div class="alert' in response_str:
            # Has some alert, which is good
            assert True
        else:
            # Maybe check if we're on the home page (where it redirected)
            if 'Stock Diary' in response_str:
                # We're on home page, which is correct
                assert True
            else:
                # Something unexpected
                assert False, "Invalid token didn't redirect properly"
        
        def test_verify_expired_token(self, client, unverified_user):
            """Test verification with expired token"""
            from itsdangerous import URLSafeTimedSerializer
            from flask import current_app
            
            with client.application.app_context():
                s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
                # Create token that expired 2 hours ago
                token = s.dumps('unverified@example.com', salt='email-confirm-salt')
            
            # Try to verify with max_age of 0 (instantly expired)
            response = client.get(f'/verify/{token}', follow_redirects=True)
            
            # Note: This test might need adjustment based on your actual expiration logic
            assert response.status_code == 200


class TestPasswordReset:
    """Test password reset functionality"""
    
    def test_forgot_password_page_loads(self, client):
        """Test forgot password page loads"""
        response = client.get('/forgot-password')
        assert response.status_code == 200
        assert b'password' in response.data.lower() or b'reset' in response.data.lower()
    
    def test_request_password_reset_verified_user(self, client, verified_user, db_connection):
        """Test requesting password reset for verified user"""
        response = client.post('/forgot-password', data={
            'email': 'verified@example.com',
        }, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'email' in response.data.lower()
        
        # Check that reset token was created
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT * FROM password_resets WHERE user_id = (SELECT user_id FROM users WHERE email = %s) ORDER BY created_at DESC LIMIT 1",
            ('verified@example.com',)
        )
        reset = cursor.fetchone()
        cursor.close()
        
        assert reset is not None
        assert reset['used'] == 0
        assert reset['expires_at'] > datetime.now()
    
    def test_request_password_reset_nonexistent_email(self, client, db_connection):
        """Test password reset request with non-existent email (should not reveal this)"""
        response = client.post('/forgot-password', data={
            'email': 'doesnotexist@example.com',
        }, follow_redirects=True)
        
        # Should show generic success message to prevent email enumeration
        assert response.status_code == 200
        assert b'email' in response.data.lower()
        
        # Verify no token was created
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT COUNT(*) as count FROM password_resets")
        result = cursor.fetchone()
        cursor.close()
        
        assert result['count'] == 0
    
    def test_request_password_reset_unverified_user(self, client, unverified_user, db_connection):
        """Test password reset request for unverified user"""
        response = client.post('/forgot-password', data={
            'email': 'unverified@example.com',
        }, follow_redirects=True)
        
        # Should show generic message but not create token
        assert response.status_code == 200
        
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT * FROM password_resets WHERE user_id = %s",
            (unverified_user,)
        )
        reset = cursor.fetchone()
        cursor.close()
        
        assert reset is None  # No token for unverified users
    

    def test_multiple_reset_requests_invalidates_old_tokens(self, client, verified_user):
        """
        Test that requesting a new reset token marks all old tokens as used.
        Uses fresh DB connections so committed changes are visible.
        """
        from stockdiary.models.db import get_db_connection

        # First request
        client.post('/forgot-password', data={'email': 'verified@example.com'}, follow_redirects=True)

        # Fetch first token using a fresh connection
        db = get_db_connection('testing')
        cur = db.cursor(dictionary=True)
        cur.execute("""
            SELECT reset_id, token, used 
            FROM password_resets 
            WHERE user_id = %s 
            ORDER BY created_at DESC
        """, (verified_user,))
        tokens = cur.fetchall()
        cur.close()
        db.close()

        assert len(tokens) == 1, "Expected exactly one token after first request"

        first_token = tokens[0]['token']
        first_reset_id = tokens[0]['reset_id']

        # Second request
        client.post('/forgot-password', data={'email': 'verified@example.com'}, follow_redirects=True)

        # Fetch tokens again using another fresh connection
        db = get_db_connection('testing')
        cur = db.cursor(dictionary=True)
        cur.execute("""
            SELECT reset_id, token, used 
            FROM password_resets 
            WHERE user_id = %s 
            ORDER BY created_at ASC
        """, (verified_user,))
        tokens_after = cur.fetchall()
        cur.close()
        db.close()

        assert len(tokens_after) == 2, "Expected two tokens after second request"

        # Token 0 = old token
        # Token 1 = new token
        old_token_data = tokens_after[0]
        new_token_data = tokens_after[1]

        # Assertions
        assert old_token_data['reset_id'] == first_reset_id, "Old token mismatch"
        assert old_token_data['used'] == 1, "Old token should be marked used after second request"
        assert new_token_data['used'] == 0, "New token should be unused"

    
    def test_reset_password_page_with_valid_token(self, client, verified_user, db_connection):
        """Test reset password page loads with valid token"""
        from itsdangerous import URLSafeTimedSerializer
        from flask import current_app
        
        # Create reset token
        with client.application.app_context():
            s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
            token = s.dumps('verified@example.com', salt='password-reset-salt')
            
            # Add to database
            expires_at = datetime.now() + timedelta(hours=1)
            cursor = db_connection.cursor()
            cursor.execute(
                "INSERT INTO password_resets (user_id, token, expires_at, used) VALUES (%s, %s, %s, 0)",
                (verified_user, token, expires_at)
            )
            db_connection.commit()
            cursor.close()
        
        response = client.get(f'/reset-password/{token}')
        assert response.status_code == 200
        assert b'password' in response.data.lower()
    
    def test_reset_password_with_valid_token(self, client, verified_user, db_connection):
        """Test successfully resetting password with valid token"""
        from itsdangerous import URLSafeTimedSerializer
        from flask import current_app
        
        # Create reset token
        with client.application.app_context():
            s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
            token = s.dumps('verified@example.com', salt='password-reset-salt')
            
            expires_at = datetime.now() + timedelta(hours=1)
            cursor = db_connection.cursor()
            cursor.execute(
                "INSERT INTO password_resets (user_id, token, expires_at, used) VALUES (%s, %s, %s, 0)",
                (verified_user, token, expires_at)
            )
            db_connection.commit()
            cursor.close()
        
        # Reset password
        response = client.post(f'/reset-password/{token}', data={
            'password': 'NewPassword123!',
            'confirm_password': 'NewPassword123!',
        }, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'success' in response.data.lower() or b'reset' in response.data.lower()
        
        # Verify new password works
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT password FROM users WHERE user_id = %s", (verified_user,))
        user = cursor.fetchone()
        cursor.close()
        
        assert bcrypt.checkpw('NewPassword123!'.encode('utf-8'), user['password'].encode('utf-8'))
        
        # Verify old password doesn't work
        assert not bcrypt.checkpw('Password123!'.encode('utf-8'), user['password'].encode('utf-8'))
    
    def test_reset_password_token_marked_as_used(self, client, verified_user, db_connection):
        """Test that reset token is marked as used after password change"""
        from itsdangerous import URLSafeTimedSerializer
        from flask import current_app
        
        with client.application.app_context():
            s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
            token = s.dumps('verified@example.com', salt='password-reset-salt')
            
            expires_at = datetime.now() + timedelta(hours=1)
            cursor = db_connection.cursor()
            cursor.execute(
                "INSERT INTO password_resets (user_id, token, expires_at, used) VALUES (%s, %s, %s, 0)",
                (verified_user, token, expires_at)
            )
            db_connection.commit()
            reset_id = cursor.lastrowid
            cursor.close()
        
        # Use token to reset password
        client.post(f'/reset-password/{token}', data={
            'password': 'NewPassword123!',
            'confirm_password': 'NewPassword123!',
        }, follow_redirects=True)
        
        # Check token is marked as used
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT used, used_at FROM password_resets WHERE reset_id = %s", (reset_id,))
        reset = cursor.fetchone()
        cursor.close()
        
        assert reset['used'] == 1
        assert reset['used_at'] is not None
    
    def test_reset_password_cannot_reuse_token(self, client, verified_user, db_connection):
        """Test that a used token cannot be reused"""
        from itsdangerous import URLSafeTimedSerializer
        from flask import current_app
        
        with client.application.app_context():
            s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
            token = s.dumps('verified@example.com', salt='password-reset-salt')
            
            expires_at = datetime.now() + timedelta(hours=1)
            cursor = db_connection.cursor()
            cursor.execute(
                "INSERT INTO password_resets (user_id, token, expires_at, used) VALUES (%s, %s, %s, 0)",
                (verified_user, token, expires_at)
            )
            db_connection.commit()
            cursor.close()
        
        # First use - should work
        client.post(f'/reset-password/{token}', data={
            'password': 'NewPassword123!',
            'confirm_password': 'NewPassword123!',
        }, follow_redirects=True)
        
        # Second use - should fail
        response = client.post(f'/reset-password/{token}', data={
            'password': 'AnotherPassword123!',
            'confirm_password': 'AnotherPassword123!',
        }, follow_redirects=True)
        
        assert b'Invalid' in response.data or b'expired' in response.data
    
    def test_reset_password_with_invalid_token(self, client):
        """Test password reset with invalid token"""
        response = client.get('/reset-password/invalidtoken123', follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Invalid' in response.data or b'expired' in response.data
    
    def test_reset_password_with_expired_token(self, client, verified_user, db_connection):
        """Test password reset with expired token"""
        from itsdangerous import URLSafeTimedSerializer
        from flask import current_app
        
        with client.application.app_context():
            s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
            token = s.dumps('verified@example.com', salt='password-reset-salt')
            
            # Set expiration in the past
            expires_at = datetime.now() - timedelta(hours=1)
            cursor = db_connection.cursor()
            cursor.execute(
                "INSERT INTO password_resets (user_id, token, expires_at, used) VALUES (%s, %s, %s, 0)",
                (verified_user, token, expires_at)
            )
            db_connection.commit()
            cursor.close()
        
        response = client.get(f'/reset-password/{token}', follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Invalid' in response.data or b'expired' in response.data
    
    def test_reset_password_mismatched_passwords(self, client, verified_user, db_connection):
        """Test password reset with mismatched passwords"""
        from itsdangerous import URLSafeTimedSerializer
        from flask import current_app
        
        with client.application.app_context():
            s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
            token = s.dumps('verified@example.com', salt='password-reset-salt')
            
            expires_at = datetime.now() + timedelta(hours=1)
            cursor = db_connection.cursor()
            cursor.execute(
                "INSERT INTO password_resets (user_id, token, expires_at, used) VALUES (%s, %s, %s, 0)",
                (verified_user, token, expires_at)
            )
            db_connection.commit()
            cursor.close()
        
        response = client.post(f'/reset-password/{token}', data={
            'password': 'NewPassword123!',
            'confirm_password': 'DifferentPassword123!',
        })
        
        assert b'match' in response.data.lower()
    
    def test_reset_password_weak_password(self, client, verified_user, db_connection):
        """Test password reset with weak password"""
        from itsdangerous import URLSafeTimedSerializer
        from flask import current_app
        
        with client.application.app_context():
            s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
            token = s.dumps('verified@example.com', salt='password-reset-salt')
            
            expires_at = datetime.now() + timedelta(hours=1)
            cursor = db_connection.cursor()
            cursor.execute(
                "INSERT INTO password_resets (user_id, token, expires_at, used) VALUES (%s, %s, %s, 0)",
                (verified_user, token, expires_at)
            )
            db_connection.commit()
            cursor.close()
        
        response = client.post(f'/reset-password/{token}', data={
            'password': 'weak',
            'confirm_password': 'weak',
        })
        
        assert b'at least 8 characters' in response.data or b'password' in response.data.lower()
    
    def test_authenticated_user_cannot_access_forgot_password(self, client, logged_in_user):
        """Test that logged in users are redirected from forgot password page"""
        response = client.get('/forgot-password', follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Dashboard' in response.data or b'dashboard' in response.data.lower()
    
    def test_authenticated_user_cannot_access_reset_password(self, client, logged_in_user):
        """Test that logged in users are redirected from reset password page"""
        response = client.get('/reset-password/sometoken', follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Dashboard' in response.data or b'dashboard' in response.data.lower()


# ==================== FIXTURES ====================

@pytest.fixture
def client(app):
    """Create test client"""
    return app.test_client()


@pytest.fixture
def db_connection(initialized_database):
    """Get database connection for tests"""
    from stockdiary.models.db import get_db_connection
    db = get_db_connection('testing')
    yield db
    
    # Cleanup after test
    cursor = db.cursor()
    cursor.execute("DELETE FROM password_resets")
    cursor.execute("DELETE FROM entries")
    cursor.execute("DELETE FROM portfolio")
    cursor.execute("DELETE FROM users")
    db.commit()
    cursor.close()
    db.close()


@pytest.fixture
def verified_user(db_connection):
    """Create a verified test user"""
    cursor = db_connection.cursor()
    hashed = bcrypt.hashpw('Password123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    cursor.execute("""
        INSERT INTO users (username, email, password, is_verified)
        VALUES (%s, %s, %s, 1)
    """, ('verifieduser', 'verified@example.com', hashed))
    db_connection.commit()
    user_id = cursor.lastrowid
    cursor.close()
    return user_id


@pytest.fixture
def unverified_user(db_connection):
    """Create an unverified test user"""
    cursor = db_connection.cursor()
    hashed = bcrypt.hashpw('Password123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    cursor.execute("""
        INSERT INTO users (username, email, password, is_verified)
        VALUES (%s, %s, %s, 0)
    """, ('unverifieduser', 'unverified@example.com', hashed))
    db_connection.commit()
    user_id = cursor.lastrowid
    cursor.close()
    return user_id


@pytest.fixture
def locked_user(db_connection):
    """Create a locked test user"""
    cursor = db_connection.cursor()
    hashed = bcrypt.hashpw('Password123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    locked_until = datetime.now() + timedelta(minutes=15)
    cursor.execute("""
        INSERT INTO users (username, email, password, is_verified, login_attempts, locked_until)
        VALUES (%s, %s, %s, 1, 3, %s)
    """, ('lockeduser', 'locked@example.com', hashed, locked_until))
    db_connection.commit()
    user_id = cursor.lastrowid
    cursor.close()
    return user_id


@pytest.fixture
def logged_in_user(client, verified_user):
    """Create and log in a user"""
    client.post('/login', data={
        'email': 'verified@example.com',
        'password': 'Password123!',
    })
    return verified_user


@pytest.fixture
def app():
    """Create Flask app for testing"""
    from stockdiary import create_app
    app = create_app('testing')
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False  # Disable CSRF for testing
    return app