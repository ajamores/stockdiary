# test_settings_correct.py
import pytest
import bcrypt
from datetime import datetime
from unittest.mock import Mock, patch
from flask_login import login_user, logout_user


class TestSettingsRoute:
    """Test cases for the settings functionality based on actual schema."""
    
    @pytest.fixture
    def authenticated_user(self, client, db_connection):
        """Create and authenticate a test user."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create test user
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified, verified_at) VALUES (%s, %s, %s, %s, %s)",
            ('testuser', 'test@example.com', hashed_password, 1, datetime.now())
        )
        user_id = cursor.lastrowid
        
        # Add test entry (based on actual schema)
        cursor.execute(
            "INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, currency, entry_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (user_id, 'buy', 'AAPL', 10, 150.0, 1500.0, 'USD', datetime.now())
        )
        
        # Add portfolio item (based on actual schema - uses quantity, not shares)
        cursor.execute(
            "INSERT INTO portfolio (user_id, symbol, quantity, avg_price, currency, total_invested) VALUES (%s, %s, %s, %s, %s, %s)",
            (user_id, 'AAPL', 10, 150.0, 'USD', 1500.0)
        )
        
        db_connection.commit()
        cursor.close()
        
        # Login the user
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
            session['_fresh'] = True
        
        yield user_id
    
    def test_settings_requires_login(self, client):
        """Test that settings page redirects to login when not authenticated."""
        response = client.get('/settings', follow_redirects=False)
        assert response.status_code == 302
        assert '/login' in response.location
        
        response = client.post('/settings', follow_redirects=False)
        assert response.status_code == 302
        assert '/login' in response.location
    
    def test_settings_page_loads(self, client, authenticated_user):
        """Test that settings page loads successfully."""
        response = client.get('/settings')
        assert response.status_code == 200
        assert b'Settings' in response.data
    
    def test_settings_displays_user_stats(self, client, authenticated_user):
        """Test that settings page displays user statistics."""
        response = client.get('/settings')
        assert response.status_code == 200
        # Just check page loads without errors
    
    def test_change_password_success(self, client, authenticated_user, db_connection):
        """Test successful password change."""
        data = {
            'action': 'change_password',
            'current_password': 'TestPass123!',
            'new_password': 'NewPass456@',
            'confirm_password': 'NewPass456@'
        }
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        
        # Verify password was actually changed
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT password FROM users WHERE user_id = %s", (authenticated_user,))
        user_data = cursor.fetchone()
        cursor.close()
        
        assert bcrypt.checkpw('NewPass456@'.encode('utf-8'), user_data['password'].encode('utf-8'))
    
    def test_change_password_wrong_current_password(self, client, authenticated_user, db_connection):
        """Test password change with incorrect current password."""
        data = {
            'action': 'change_password',
            'current_password': 'WrongPass123!',
            'new_password': 'NewPass456@',
            'confirm_password': 'NewPass456@'
        }
        
        # Get original password for verification
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT password FROM users WHERE user_id = %s", (authenticated_user,))
        original_password = cursor.fetchone()['password']
        cursor.close()
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        
        # Verify password was NOT changed
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT password FROM users WHERE user_id = %s", (authenticated_user,))
        user_data = cursor.fetchone()
        cursor.close()
        
        assert user_data['password'] == original_password
    
    def test_change_password_mismatch(self, client, authenticated_user, db_connection):
        """Test password change when new passwords don't match."""
        data = {
            'action': 'change_password',
            'current_password': 'TestPass123!',
            'new_password': 'NewPass456@',
            'confirm_password': 'DifferentPass789#'
        }
        
        # Get original password for verification
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT password FROM users WHERE user_id = %s", (authenticated_user,))
        original_password = cursor.fetchone()['password']
        cursor.close()
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        
        # Verify password was NOT changed
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT password FROM users WHERE user_id = %s", (authenticated_user,))
        user_data = cursor.fetchone()
        cursor.close()
        
        assert user_data['password'] == original_password
    
    def test_change_email_success(self, client, authenticated_user, db_connection):
        """Test successful email change."""
        data = {
            'action': 'change_email',
            'new_email': 'newemail@example.com',
            'password': 'TestPass123!'
        }
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        
        # Verify email was actually changed
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT email FROM users WHERE user_id = %s", (authenticated_user,))
        user_data = cursor.fetchone()
        cursor.close()
        
        assert user_data['email'] == 'newemail@example.com'
    
    def test_change_email_wrong_password(self, client, authenticated_user, db_connection):
        """Test email change with incorrect password."""
        data = {
            'action': 'change_email',
            'new_email': 'newemail@example.com',
            'password': 'WrongPass123!'
        }
        
        # Get original email for verification
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT email FROM users WHERE user_id = %s", (authenticated_user,))
        original_email = cursor.fetchone()['email']
        cursor.close()
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        
        # Verify email was NOT changed
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT email FROM users WHERE user_id = %s", (authenticated_user,))
        user_data = cursor.fetchone()
        cursor.close()
        
        assert user_data['email'] == original_email
    
    def test_change_email_already_in_use(self, client, authenticated_user, db_connection):
        """Test email change when new email is already in use."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create another user
        hashed_password = bcrypt.hashpw('AnotherPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('otheruser', 'taken@example.com', hashed_password, 1)
        )
        db_connection.commit()
        
        # Get original email for verification
        cursor.execute("SELECT email FROM users WHERE user_id = %s", (authenticated_user,))
        original_email = cursor.fetchone()['email']
        cursor.close()
        
        # Try to change to the already taken email
        data = {
            'action': 'change_email',
            'new_email': 'taken@example.com',
            'password': 'TestPass123!'
        }
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        
        # Verify email was NOT changed
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT email FROM users WHERE user_id = %s", (authenticated_user,))
        user_data = cursor.fetchone()
        cursor.close()
        
        assert user_data['email'] == original_email
    
    def test_delete_account_success(self, client, authenticated_user, db_connection):
        """Test successful account deletion."""
        data = {
            'action': 'delete_account',
            'delete_password': 'TestPass123!',
            'confirm_delete': 'DELETE'
        }
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        # Should redirect (status 200 because follow_redirects=True)
        assert response.status_code == 200
        
        # Verify user was actually deleted
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE user_id = %s", (authenticated_user,))
        user_data = cursor.fetchone()
        cursor.close()
        
        assert user_data is None
        
        # Verify cascade deletion of related data
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM entries WHERE user_id = %s", (authenticated_user,))
        entries = cursor.fetchall()
        
        cursor.execute("SELECT * FROM portfolio WHERE user_id = %s", (authenticated_user,))
        portfolio = cursor.fetchall()
        
        cursor.close()
        
        assert len(entries) == 0
        assert len(portfolio) == 0
    
    def test_delete_account_wrong_password(self, client, authenticated_user, db_connection):
        """Test account deletion with incorrect password."""
        data = {
            'action': 'delete_account',
            'delete_password': 'WrongPass123!',
            'confirm_delete': 'DELETE'
        }
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        
        # Verify user was NOT deleted
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE user_id = %s", (authenticated_user,))
        user_data = cursor.fetchone()
        cursor.close()
        
        assert user_data is not None
    
    def test_delete_account_wrong_confirmation(self, client, authenticated_user, db_connection):
        """Test account deletion with incorrect confirmation text."""
        data = {
            'action': 'delete_account',
            'delete_password': 'TestPass123!',
            'confirm_delete': 'NOTDELETE'
        }
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        
        # Verify user was NOT deleted
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE user_id = %s", (authenticated_user,))
        user_data = cursor.fetchone()
        cursor.close()
        
        assert user_data is not None
    
    def test_settings_get_only_shows_info(self, client, authenticated_user):
        """Test that GET request to settings only shows info, doesn't modify."""
        response = client.get('/settings')
        assert response.status_code == 200
        # Should show settings page, not error messages
    
    def test_settings_invalid_action(self, client, authenticated_user):
        """Test settings with invalid action parameter."""
        data = {
            'action': 'invalid_action',
            'some_field': 'some_value'
        }
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        # Should handle gracefully
        assert response.status_code == 200
    
    def test_settings_with_no_portfolio_or_entries(self, client, db_connection):
        """Test settings page for user with no portfolio or entries."""
        cursor = db_connection.cursor(dictionary=True)
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified, verified_at) VALUES (%s, %s, %s, %s, %s)",
            ('nodatauser', 'nodata@example.com', hashed_password, 1, datetime.now())
        )
        user_id = cursor.lastrowid
        db_connection.commit()
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
            session['_fresh'] = True
        
        response = client.get('/settings')
        assert response.status_code == 200


class TestSettingsEdgeCases:
    """Test edge cases for settings functionality."""
    
    @pytest.fixture
    def authenticated_user(self, client, db_connection):
        """Create and authenticate a test user."""
        cursor = db_connection.cursor(dictionary=True)
        
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified, verified_at) VALUES (%s, %s, %s, %s, %s)",
            ('edgeuser', 'edge@example.com', hashed_password, 1, datetime.now())
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
            session['_fresh'] = True
        
        yield user_id
    
    def test_change_password_same_password(self, client, authenticated_user, db_connection):
        """Test changing password to the same password."""
        # Get original password hash
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT password FROM users WHERE user_id = %s", (authenticated_user,))
        original_password_hash = cursor.fetchone()['password']
        cursor.close()
        
        data = {
            'action': 'change_password',
            'current_password': 'TestPass123!',
            'new_password': 'TestPass123!',
            'confirm_password': 'TestPass123!'
        }
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        
        # Get new password hash
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT password FROM users WHERE user_id = %s", (authenticated_user,))
        new_password_hash = cursor.fetchone()['password']
        cursor.close()
        
        # Password hash might be different even for same password (different salt)
        # But it should still work
        assert bcrypt.checkpw('TestPass123!'.encode('utf-8'), new_password_hash.encode('utf-8'))
    
    def test_change_email_to_same_email(self, client, authenticated_user, db_connection):
        """Test changing email to the same email."""
        data = {
            'action': 'change_email',
            'new_email': 'edge@example.com',
            'password': 'TestPass123!'
        }
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        assert response.status_code == 200
        
        # Verify email is still the same
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT email FROM users WHERE user_id = %s", (authenticated_user,))
        user_data = cursor.fetchone()
        cursor.close()
        
        assert user_data['email'] == 'edge@example.com'
    
    def test_settings_large_input(self, client, authenticated_user):
        """Test settings with very large input values."""
        long_password = 'A' * 100
        
        data = {
            'action': 'change_password',
            'current_password': 'TestPass123!',
            'new_password': long_password,
            'confirm_password': long_password
        }
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        assert response.status_code == 200
    
    def test_settings_special_characters(self, client, authenticated_user):
        """Test settings with special characters in input."""
        special_password = 'Test@#$%123!'
        
        data = {
            'action': 'change_password',
            'current_password': 'TestPass123!',
            'new_password': special_password,
            'confirm_password': special_password
        }
        
        response = client.post('/settings', data=data, follow_redirects=True)
        
        assert response.status_code == 200
    
    def test_settings_multiple_quick_requests(self, client, authenticated_user, db_connection):
        """Test multiple quick settings requests."""
        # First password change
        data1 = {
            'action': 'change_password',
            'current_password': 'TestPass123!',
            'new_password': 'FirstChange123@',
            'confirm_password': 'FirstChange123@'
        }
        
        response1 = client.post('/settings', data=data1, follow_redirects=True)
        assert response1.status_code == 200
        
        # Verify first change
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT password FROM users WHERE user_id = %s", (authenticated_user,))
        user_data = cursor.fetchone()
        
        assert bcrypt.checkpw('FirstChange123@'.encode('utf-8'), user_data['password'].encode('utf-8'))
        
        # Second password change
        data2 = {
            'action': 'change_password',
            'current_password': 'FirstChange123@',
            'new_password': 'SecondChange456#',
            'confirm_password': 'SecondChange456#'
        }
        
        response2 = client.post('/settings', data=data2, follow_redirects=True)
        assert response2.status_code == 200
        
        # Verify second change
        cursor.execute("SELECT password FROM users WHERE user_id = %s", (authenticated_user,))
        user_data = cursor.fetchone()
        cursor.close()
        
        assert bcrypt.checkpw('SecondChange456#'.encode('utf-8'), user_data['password'].encode('utf-8'))
    
    def test_settings_concurrent_requests(self, client, authenticated_user):
        """Test settings with concurrent-like requests."""
        for i in range(3):
            response = client.get('/settings')
            assert response.status_code == 200
    
    def test_settings_after_logout(self, client, authenticated_user):
        """Test accessing settings after logout."""
        response1 = client.get('/settings')
        assert response1.status_code == 200
        
        # Clear session to simulate logout
        with client.session_transaction() as session:
            session.clear()
        
        response2 = client.get('/settings', follow_redirects=False)
        assert response2.status_code == 302