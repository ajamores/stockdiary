import pytest

class TestSessionSecurity:
    """Simplified session security tests"""
    
    def test_session_configuration(self, app):
        """Test that session security is configured"""
        # Check essential session security settings
        assert app.config['SESSION_COOKIE_HTTPONLY'] == True, \
            "SESSION_COOKIE_HTTPONLY should be True"
        assert app.config['SESSION_COOKIE_SAMESITE'] == 'Lax', \
            "SESSION_COOKIE_SAMESITE should be 'Lax'"
        
        # Check session timeout
        assert 'PERMANENT_SESSION_LIFETIME' in app.config, \
            "PERMANENT_SESSION_LIFETIME should be configured"
        
        print(f"Session lifetime: {app.config['PERMANENT_SESSION_LIFETIME']}")
    
    def test_session_cookie_headers(self, client):
        """Test that responses include proper security headers"""
        # Test a page that should set cookies
        response = client.get('/login')
        
        # Check security headers
        assert 'X-Content-Type-Options' in response.headers
        assert response.headers['X-Content-Type-Options'] == 'nosniff'
        assert 'X-Frame-Options' in response.headers
        assert response.headers['X-Frame-Options'] == 'SAMEORIGIN'
        
        # If there's a cookie, check its flags in the test output
        cookie_header = response.headers.get('Set-Cookie', '')
        if cookie_header:
            print(f"Cookie header: {cookie_header}")
    
    def test_basic_session_flow(self, client, db_connection):
        """Test basic login/logout flow works"""
        import bcrypt
        
        # Create test user
        cursor = db_connection.cursor()
        
        # Clean up
        cursor.execute("DELETE FROM users WHERE email = %s", ('basic_test@example.com',))
        
        # Create user
        hashed = bcrypt.hashpw('Test123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute("""
            INSERT INTO users (username, email, password, is_verified)
            VALUES (%s, %s, %s, 1)
        """, ('basic_test', 'basic_test@example.com', hashed))
        db_connection.commit()
        cursor.close()
        
        # Login
        login_response = client.post('/login', data={
            'email': 'basic_test@example.com',
            'password': 'Test123!'
        }, follow_redirects=True)
        
        # Check login succeeded
        assert login_response.status_code == 200
        assert b'Dashboard' in login_response.data or \
               b'dashboard' in login_response.data.lower() or \
               b'Welcome' in login_response.data
        
        # Logout
        logout_response = client.get('/logout', follow_redirects=True)
        assert logout_response.status_code == 200
        assert b'Login' in logout_response.data or b'login' in logout_response.data.lower()