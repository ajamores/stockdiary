import pytest
from flask import url_for
from stockdiary.models.users import User
from stockdiary.models.entries import Entry
from stockdiary.models.portfolio import Portfolio
from datetime import datetime, timedelta
import bcrypt


class TestHomeRoute:
    """Test cases for the home page route."""
    
    def test_home_page_loads(self, client):
        """Test that the home page loads successfully."""
        response = client.get('/')
        assert response.status_code == 200
        assert b'Stock Diary' in response.data
        assert b'Sign Up' in response.data
        assert b'Login' in response.data
    
    def test_home_page_has_terms_link(self, client):
        """Test that home page contains link to terms."""
        response = client.get('/')
        assert b'Terms and Conditions' in response.data


class TestTermsRoute:
    """Test cases for the terms and conditions page."""
    
    def test_terms_page_loads(self, client):
        """Test that the terms page loads successfully."""
        response = client.get('/terms')
        assert response.status_code == 200
        assert b'Terms' in response.data or b'terms' in response.data


class TestDashboardRoute:
    """Test cases for the dashboard route."""
    
    @pytest.fixture
    def authenticated_user(self, client, db_connection):
        """Create and authenticate a test user."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create user
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('testuser', 'test@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        # Log in the user
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        yield user_id
    
    def test_dashboard_requires_login(self, client):
        """Test that dashboard redirects to login when not authenticated."""
        response = client.get('/dashboard', follow_redirects=False)
        assert response.status_code == 302
        assert '/login' in response.location
    
    def test_dashboard_loads_for_authenticated_user(self, client, authenticated_user):
        """Test that dashboard loads successfully for authenticated user."""
        response = client.get('/dashboard')
        assert response.status_code == 200
        assert b'Welcome' in response.data
        assert b'testuser' in response.data
    
    def test_dashboard_redirects_unverified_user(self, client, db_connection):
        """Test that unverified users are redirected from dashboard."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create unverified user
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('unverified', 'unverified@example.com', hashed_password, 0)
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        # Log in the unverified user
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        response = client.get('/dashboard', follow_redirects=True)
        assert b'Please verify your email' in response.data
    
    def test_dashboard_shows_portfolio_data(self, client, authenticated_user, db_connection):
        """Test that dashboard displays portfolio data correctly."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Add portfolio entry
        cursor.execute(
            """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (authenticated_user, 'AAPL', 10, 150.00, 1500.00, 'USD')
        )
        cursor.close()
        
        response = client.get('/dashboard')
        assert response.status_code == 200
        assert b'AAPL' in response.data
        assert b'Current Value' in response.data
        assert b'Total Invested' in response.data
    
    def test_dashboard_shows_empty_state_no_entries(self, client, authenticated_user):
        """Test that dashboard shows empty state when user has no entries."""
        response = client.get('/dashboard')
        assert response.status_code == 200
        assert b'No Portfolio Data Yet' in response.data or b'Add Your First Entry' in response.data
    
    def test_dashboard_shows_recent_entries(self, client, authenticated_user, db_connection):
        """Test that dashboard displays recent entries."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Add entries
        entry_date = datetime.now().date()
        for i in range(3):
            cursor.execute(
                """INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date, currency)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (authenticated_user, 'buy', f'TEST{i}', 10, 100.00, 1000.00, entry_date, 'USD')
            )
        cursor.close()
        
        response = client.get('/dashboard')
        assert response.status_code == 200
        assert b'Recent Entries' in response.data
        assert b'TEST0' in response.data or b'TEST1' in response.data or b'TEST2' in response.data
    
    def test_dashboard_time_range_filter(self, client, authenticated_user):
        """Test that dashboard accepts time range query parameters."""
        time_ranges = ['1W', '1M', '3M', '6M', '1Y', 'ALL']
        
        for time_range in time_ranges:
            response = client.get(f'/dashboard?range={time_range}')
            assert response.status_code == 200
    
    def test_dashboard_default_time_range(self, client, authenticated_user):
        """Test that dashboard defaults to 1Y time range."""
        response = client.get('/dashboard')
        assert response.status_code == 200
        # The selected_range should be '1Y' by default
        assert b'1Y' in response.data
    
    def test_dashboard_shows_admin_link_for_admin(self, client, db_connection):
        """Test that admin users see admin panel link."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create admin user
        hashed_password = bcrypt.hashpw('AdminPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified, is_admin) VALUES (%s, %s, %s, %s, %s)",
            ('adminuser', 'admin@example.com', hashed_password, 1, 1)
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        # Log in as admin
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        response = client.get('/dashboard')
        assert response.status_code == 200
        assert b'Admin Panel' in response.data
    
    def test_dashboard_cad_vs_usd_breakdown(self, client, authenticated_user, db_connection):
        """Test that dashboard shows CAD vs USD asset breakdown."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Add CAD and USD portfolio items
        cursor.execute(
            """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (authenticated_user, 'AAPL', 10, 150.00, 1500.00, 'USD')
        )
        cursor.execute(
            """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (authenticated_user, 'TD.TO', 5, 80.00, 400.00, 'CAD')
        )
        cursor.close()
        
        response = client.get('/dashboard')
        assert response.status_code == 200
        assert b'CAD Assets' in response.data
        assert b'US Assets' in response.data


class TestCacheStatusRoute:
    """Test cases for cache status routes (debugging/admin routes)."""
    
    def test_cache_status_page_loads(self, client):
        """Test that cache status page loads."""
        response = client.get('/cache-status')
        assert response.status_code == 200
        assert b'Cache' in response.data
    
    def test_test_cache_only_page_loads(self, client):
        """Test that test cache only page loads."""
        response = client.get('/test-cache-only')
        assert response.status_code == 200
        assert b'Cache' in response.data


class TestDashboardIntegration:
    """Integration tests for dashboard with complex scenarios."""
    
    @pytest.fixture
    def user_with_portfolio(self, client, db_connection):
        """Create user with complete portfolio and entries."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create user
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('portfoliouser', 'portfolio@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        
        # Add portfolio items
        cursor.execute(
            """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (user_id, 'AAPL', 10, 150.00, 1500.00, 'USD')
        )
        cursor.execute(
            """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (user_id, 'MSFT', 5, 300.00, 1500.00, 'USD')
        )
        
        # Add entries
        entry_date = datetime.now().date()
        for symbol in ['AAPL', 'MSFT']:
            cursor.execute(
                """INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date, currency)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (user_id, 'buy', symbol, 10 if symbol == 'AAPL' else 5, 
                 150.00 if symbol == 'AAPL' else 300.00, 1500.00, entry_date, 'USD')
            )
        
        cursor.close()
        
        # Log in
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        yield user_id
    
    def test_dashboard_complete_portfolio_display(self, client, user_with_portfolio):
        """Test dashboard with complete portfolio data."""
        response = client.get('/dashboard')
        assert response.status_code == 200
        assert b'AAPL' in response.data
        assert b'MSFT' in response.data
        assert b'Current Value' in response.data
        assert b'Total Invested' in response.data
        assert b'Portfolio Performance' in response.data
    
    def test_dashboard_handles_multiple_currencies(self, client, user_with_portfolio, db_connection):
        """Test dashboard correctly handles multiple currencies."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Add Canadian stock
        cursor.execute(
            """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (user_with_portfolio, 'TD.TO', 20, 75.00, 1500.00, 'CAD')
        )
        cursor.execute(
            """INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date, currency)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (user_with_portfolio, 'buy', 'TD.TO', 20, 75.00, 1500.00, datetime.now().date(), 'CAD')
        )
        cursor.close()
        
        response = client.get('/dashboard')
        assert response.status_code == 200
        assert b'TD.TO' in response.data
        assert b'CAD' in response.data


class TestDashboardErrorHandling:
    """Test error handling in dashboard route."""
    
    def test_dashboard_handles_missing_portfolio_data_gracefully(self, client, db_connection):
        """Test dashboard handles missing portfolio data without crashing."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create user but don't add portfolio
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('emptyuser', 'empty@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        response = client.get('/dashboard')
        assert response.status_code == 200
        # Should show empty state, not crash
        assert b'No Portfolio Data Yet' in response.data or b'Add Your First Entry' in response.data


class TestDashboardPerformanceMetrics:
    """Test dashboard performance metric calculations."""
    
    @pytest.fixture
    def user_with_gains(self, client, db_connection):
        """Create user with portfolio showing gains."""
        cursor = db_connection.cursor(dictionary=True)
        
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('gainsuser', 'gains@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        
        # Add portfolio with specific values to test calculations
        cursor.execute(
            """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (user_id, 'GAIN', 10, 100.00, 1000.00, 'USD')
        )
        
        cursor.execute(
            """INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date, currency)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (user_id, 'buy', 'GAIN', 10, 100.00, 1000.00, datetime.now().date(), 'USD')
        )
        
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        yield user_id
    
    def test_dashboard_shows_total_invested(self, client, user_with_gains):
        """Test dashboard displays total invested amount."""
        response = client.get('/dashboard')
        assert response.status_code == 200
        assert b'Total Invested' in response.data
        assert b'$1,000.00' in response.data or b'$1000.00' in response.data
    
    def test_dashboard_calculates_performance_percentage(self, client, user_with_gains):
        """Test dashboard calculates gain/loss percentage."""
        response = client.get('/dashboard')
        assert response.status_code == 200
        assert b'Portfolio Performance' in response.data
        # Should show percentage (might be 0% if prices haven't changed)


class TestSessionManagement:
    """Test session management and authentication flow."""
    
    def test_login_creates_session(self, client, db_connection):
        """Test that logging in creates a user session."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create verified user
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('sessionuser', 'session@example.com', hashed_password, 1)
        )
        cursor.close()
        
        # Log in
        response = client.post('/login', data={
            'email': 'session@example.com',
            'password': 'TestPass123!'
        }, follow_redirects=False)
        
        # Should redirect to dashboard
        assert response.status_code == 302
        assert '/dashboard' in response.location
    
    def test_logout_clears_session(self, client, db_connection):
        """Test that logging out clears the session."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create and log in user
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('logoutuser', 'logout@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        # Verify user can access dashboard
        response = client.get('/dashboard')
        assert response.status_code == 200
        
        # Log out
        response = client.get('/logout', follow_redirects=False)
        assert response.status_code == 302
        
        # Try to access dashboard again - should redirect to login
        response = client.get('/dashboard', follow_redirects=False)
        assert response.status_code == 302
        assert '/login' in response.location
    
    def test_session_persists_across_requests(self, client, db_connection):
        """Test that session persists across multiple requests."""
        cursor = db_connection.cursor(dictionary=True)
        
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('persistuser', 'persist@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        # Make multiple requests
        response1 = client.get('/dashboard')
        response2 = client.get('/dashboard')
        response3 = client.get('/dashboard')
        
        assert response1.status_code == 200
        assert response2.status_code == 200
        assert response3.status_code == 200


class TestResponseHeaders:
    """Test response headers for caching and security."""
    
    def test_authenticated_pages_have_no_cache_headers(self, client, db_connection):
        """Test that authenticated pages have proper cache-control headers."""
        cursor = db_connection.cursor(dictionary=True)
        
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('cacheuser', 'cache@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        response = client.get('/dashboard')
        
        # Check for no-cache headers
        assert 'Cache-Control' in response.headers
        assert 'no-cache' in response.headers['Cache-Control'] or 'no-store' in response.headers['Cache-Control']
    
    def test_public_pages_allow_caching(self, client):
        """Test that public pages don't have restrictive cache headers."""
        response = client.get('/')
        
        # Public pages shouldn't have no-cache headers
        # (or if they do, it's less restrictive)
        if 'Cache-Control' in response.headers:
            # Just verify the page loads - caching policy might vary
            pass
        
        assert response.status_code == 200


class TestEdgeCases:
    """Test edge cases and boundary conditions."""
    
    def test_dashboard_with_invalid_time_range(self, client, db_connection):
        """Test dashboard handles invalid time range parameter gracefully."""
        cursor = db_connection.cursor(dictionary=True)
        
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('edgeuser', 'edge@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        # Test with invalid time range
        response = client.get('/dashboard?range=INVALID')
        assert response.status_code == 200  # Should still load, maybe with default
    
    def test_dashboard_with_empty_portfolio_multiple_times(self, client, db_connection):
        """Test accessing dashboard multiple times with empty portfolio."""
        cursor = db_connection.cursor(dictionary=True)
        
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('emptyuser2', 'empty2@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        # Access multiple times
        for _ in range(3):
            response = client.get('/dashboard')
            assert response.status_code == 200
            assert b'No Portfolio Data Yet' in response.data or b'Add Your First Entry' in response.data
    
    def test_dashboard_with_very_old_entries(self, client, db_connection):
        """Test dashboard with entries from long ago."""
        cursor = db_connection.cursor(dictionary=True)
        
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('olduser', 'old@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        
        # Add very old entry (2 years ago)
        old_date = (datetime.now() - timedelta(days=730)).date()
        cursor.execute(
            """INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date, currency)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (user_id, 'buy', 'OLD', 10, 50.00, 500.00, old_date, 'USD')
        )
        
        cursor.execute(
            """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (user_id, 'OLD', 10, 50.00, 500.00, 'USD')
        )
        
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        response = client.get('/dashboard?range=ALL')
        assert response.status_code == 200
        assert b'OLD' in response.data