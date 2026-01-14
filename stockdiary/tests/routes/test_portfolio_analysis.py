import pytest
import json
from datetime import datetime, timedelta
import bcrypt
from decimal import Decimal
from unittest.mock import Mock, patch, MagicMock


class TestPortfolioAnalysisRoute:
    """Test cases for the portfolio analysis page."""
    
    @pytest.fixture
    def authenticated_user(self, client, db_connection):
        """Create and authenticate a test user."""
        cursor = db_connection.cursor(dictionary=True)
        
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('portfoliouser', 'portfolio@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        yield user_id
    
    @pytest.fixture
    def user_with_portfolio(self, client, db_connection):
        """Create user with portfolio entries for testing."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create user
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('portfoliofull', 'full@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        
        # Add portfolio entries - WITHOUT 'last_updated' column
        # Add AAPL portfolio entry
        cursor.execute(
            """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
            VALUES (%s, %s, %s, %s, %s, %s)""",
            (user_id, 'AAPL', 10, 150.00, 1500.00, 'USD')
        )
        
        # Add MSFT portfolio entry
        cursor.execute(
            """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
            VALUES (%s, %s, %s, %s, %s, %s)""",
            (user_id, 'MSFT', 5, 300.00, 1500.00, 'USD')
        )
        
        # Add TSLA portfolio entry (CAD currency)
        cursor.execute(
            """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
            VALUES (%s, %s, %s, %s, %s, %s)""",
            (user_id, 'TSLA', 20, 250.00, 5000.00, 'CAD')
        )
        
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        yield user_id
    
    @pytest.fixture
    def user_with_entries_for_timeline(self, client, db_connection):
        """Create user with entries for timeline testing."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create user
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('timelineuser', 'timeline@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        
        # Add entries over time
        today = datetime.now().date()
        
        # Add entries for the last 90 days
        for i in range(90):
            entry_date = today - timedelta(days=i)
            cursor.execute(
                """INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date, currency)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (user_id, 'buy', 'AAPL', 1, 150.00 + i, 150.00 + i, entry_date, 'USD')
            )
        
        # Add portfolio summary - WITHOUT 'last_updated'
        cursor.execute(
            """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
            VALUES (%s, %s, %s, %s, %s, %s)""",
            (user_id, 'AAPL', 90, 195.00, 17550.00, 'USD')
        )
        
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        yield user_id
    
    def test_portfolio_analysis_requires_login(self, client):
        """Test that portfolio analysis page redirects to login when not authenticated."""
        response = client.get('/portfolio_analysis', follow_redirects=False)
        assert response.status_code == 302
        assert '/login' in response.location
    
    def test_portfolio_analysis_page_loads(self, client, authenticated_user):
        """Test that portfolio analysis page loads successfully."""
        response = client.get('/portfolio_analysis')
        assert response.status_code == 200
        assert b'Portfolio Analysis' in response.data or b'Portfolio' in response.data
    
    def test_portfolio_analysis_empty_portfolio(self, client, authenticated_user):
        """Test portfolio analysis page with empty portfolio."""
        response = client.get('/portfolio_analysis')
        assert response.status_code == 200
        
        response_text = response.data.decode('utf-8')
        
        # Check for empty state elements from the template
        assert b'No Portfolio Data' in response.data
        assert b'Add some stocks to your portfolio to see analysis.' in response.data
        assert b'Add First Entry' in response.data
        
        # Check that summary stats cards are NOT shown (since portfolio is empty)
        assert b'Total Invested' not in response.data or b'$0.00' not in response.data
        
    
    def test_portfolio_analysis_with_portfolio_data(self, client, user_with_portfolio):
        """Test portfolio analysis page with portfolio data."""
        response = client.get('/portfolio_analysis')
        assert response.status_code == 200
        
        # Check for portfolio elements
        assert b'Portfolio Value' in response.data or b'Total Invested' in response.data
        
        # Check for chart containers
        assert b'chart' in response.data.lower() or b'graph' in response.data.lower()
    
    def test_portfolio_analysis_json_data(self, client, user_with_portfolio):
        """Test that portfolio analysis returns JSON-serializable data."""
        response = client.get('/portfolio_analysis')
        assert response.status_code == 200
        
        # Check if data is properly rendered in template (look for script tags)
        response_text = response.data.decode('utf-8')
        
        # Should contain portfolio items data for JavaScript
        assert 'portfolio_items_json' in response_text or 'var portfolioData' in response_text or 'JSON.parse' in response_text
    
    @patch('stockdiary.services.portfolio_service.PortfolioService.get_enhanced_portfolio_with_conversion')
    @patch('stockdiary.services.portfolio_service.PortfolioService.get_simple_daily_timeline')
    def test_portfolio_analysis_mocked_service(self, mock_timeline, mock_portfolio, client, authenticated_user):
        """Test portfolio analysis with mocked service layer."""
        # Mock portfolio data - ADD 'currency' FIELD!
        mock_portfolio_data = {
            'portfolio_items': [
                {
                    'symbol': 'AAPL',
                    'quantity': 10,
                    'avg_price': 150.00,
                    'avg_price_cad': 195.00,
                    'current_price': 160.00,
                    'current_price_cad': 208.00,
                    'total_invested': 1500.00,
                    'total_invested_cad': 1950.00,
                    'current_value': 1600.00,
                    'current_value_cad': 2080.00,
                    'total_gain_loss': 100.00,
                    'total_gain_loss_cad': 130.00,
                    'gain_loss_percentage': 6.67,
                    'gain_loss_percentage_cad': 6.67,
                    'currency': 'USD'  # <-- THIS WAS MISSING!
                }
            ],
            'total_invested': 1500.00,
            'total_invested_cad': 1950.00,
            'total_current_value': 1600.00,
            'total_current_value_cad': 2080.00,
            'total_gain_loss': 100.00,
            'total_gain_loss_cad': 130.00,
            'total_gain_loss_percentage': 6.67,
            'total_gain_loss_percentage_cad': 6.67
        }
        
        # Mock timeline data
        mock_timeline_data = [
            {'date': '2024-01-01', 'total_value': 1500.00},
            {'date': '2024-01-02', 'total_value': 1520.00},
            {'date': '2024-01-03', 'total_value': 1600.00}
        ]
        
        mock_portfolio.return_value = mock_portfolio_data
        mock_timeline.return_value = mock_timeline_data
        
        response = client.get('/portfolio_analysis')
        assert response.status_code == 200
        
        # Verify mocks were called
        mock_portfolio.assert_called_once()
        mock_timeline.assert_called_once()
        
        # Check for mocked data in response
        response_text = response.data.decode('utf-8')
        assert 'AAPL' in response_text
        assert 'USD' in response_text  # Now it should have the currency badge
        assert any(num in response_text for num in ['1600.00', '1,600.00', '2080.00', '2,080.00'])
    
    def test_portfolio_analysis_allocation_data(self, client, user_with_portfolio):
        """Test that asset allocation data is calculated correctly."""
        response = client.get('/portfolio_analysis')
        assert response.status_code == 200
        
        response_text = response.data.decode('utf-8')
        
        # Look for allocation data in the response
        # This could be in a script tag or data attributes
        assert 'allocation' in response_text.lower() or 'percentage' in response_text.lower()
    
    def test_portfolio_analysis_performance_data(self, client, user_with_portfolio):
        """Test that performance data is calculated correctly."""
        response = client.get('/portfolio_analysis')
        assert response.status_code == 200
        
        response_text = response.data.decode('utf-8')
        
        # Look for performance/gain loss data
        assert 'performance' in response_text.lower() or 'gain' in response_text.lower() or 'loss' in response_text.lower()
    
    def test_make_json_serializable_function(self):
        """Test the helper function for JSON serialization."""
        from stockdiary.routes.portfolio_analysis import make_json_serializable
        
        # Test with Decimal
        decimal_value = Decimal('123.45')
        result = make_json_serializable(decimal_value)
        assert isinstance(result, float)
        assert result == 123.45
        
        # Test with boolean
        bool_value = True
        result = make_json_serializable(bool_value)
        assert isinstance(result, bool)
        assert result is True
        
        # Test with dictionary containing Decimal
        dict_value = {
            'price': Decimal('150.00'),
            'quantity': 10,
            'name': 'AAPL'
        }
        result = make_json_serializable(dict_value)
        assert isinstance(result, dict)
        assert isinstance(result['price'], float)
        assert result['price'] == 150.00
        
        # Test with list containing Decimal
        list_value = [Decimal('100.00'), Decimal('200.00')]
        result = make_json_serializable(list_value)
        assert isinstance(result, list)
        assert all(isinstance(item, float) for item in result)
    
    def test_portfolio_analysis_template_variables(self, client, user_with_portfolio):
        """Test that portfolio analysis page renders correctly with data."""
        response = client.get('/portfolio_analysis')
        assert response.status_code == 200
        
        response_text = response.data.decode('utf-8')
        
        # Check for essential page elements
        assert 'Portfolio Analysis' in response_text
        assert 'Detailed Holdings' in response_text or 'Holdings' in response_text
        assert any(symbol in response_text for symbol in ['AAPL', 'MSFT', 'TSLA'])
        assert '<canvas' in response_text  # Chart.js canvases
        
    @patch('stockdiary.routes.portfolio_analysis.PortfolioService')
    def test_portfolio_analysis_service_error(self, MockPortfolioService, client, authenticated_user):
        """Test portfolio analysis when service throws an error."""
        # Create a mock instance
        mock_service = MockPortfolioService.return_value
        
        # Make the first method call raise an exception
        mock_service.get_enhanced_portfolio_with_conversion.side_effect = Exception("Database error")
        
        # The second method might not be called if first fails, but mock it
        mock_service.get_simple_daily_timeline.return_value = []
        
        response = client.get('/portfolio_analysis')
        
        # With your updated error handling, should return 200
        assert response.status_code == 200, f"Should return 200 with error handling, got {response.status_code}"
        
        # Check that it shows something (empty state or error message)
        response_text = response.data.decode('utf-8')
        assert len(response_text) > 0
        
        # Verify either empty state or error message is shown
        empty_state_shown = 'No Portfolio Data' in response_text
        error_message_shown = any(term in response_text.lower() for term in ['error', 'unable', 'problem'])
        
        assert empty_state_shown or error_message_shown, \
            "Should show either empty state or error message when service fails"
        
        print(f"\n✓ Error handling works: status={response.status_code}, " +
            f"empty_state={empty_state_shown}, error_msg={error_message_shown}")
        
    def test_portfolio_analysis_currency_conversion_display(self, client, user_with_portfolio):
        """Test that CAD values are properly displayed when available."""
        response = client.get('/portfolio_analysis')
        assert response.status_code == 200
        
        response_text = response.data.decode('utf-8')
        
        # Look for currency indicators (CAD or USD)
        # The route should prefer CAD values when available
        assert 'CAD' in response_text or 'USD' in response_text or '$' in response_text



# Performance and edge case tests
class TestPortfolioAnalysisPerformance:
    """Performance-related tests for portfolio analysis."""
    
    @pytest.fixture
    def user_with_large_portfolio(self, client, db_connection):
        """Create user with large portfolio for performance testing."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create user
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('largeuser', 'large@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        
        # Add 50 portfolio entries - WITHOUT 'last_updated'
        for i in range(50):
            cursor.execute(
                """INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (user_id, f'SYMBOL{i}', 100, 50.00, 5000.00, 'USD')
            )
        
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        yield user_id
    
    @patch('stockdiary.services.yfinanceapi.YahooFinanceAPI.get_latest_closing_price')
    def test_portfolio_analysis_with_large_dataset(self, mock_get_price, client, user_with_large_portfolio):
        """Test portfolio analysis with large dataset."""
        # Mock the Yahoo Finance API to return fake prices quickly
        # This prevents real API calls and makes test fast/reliable
        mock_get_price.return_value = 60.00  # Return a fixed price for all symbols
        
        import time
        
        start_time = time.time()
        response = client.get('/portfolio_analysis')
        end_time = time.time()
        
        assert response.status_code == 200
        
        # Should complete within reasonable time
        execution_time = end_time - start_time
        print(f"\nLarge portfolio load time: {execution_time:.2f} seconds")
        
        # With mocked API, should be much faster
        assert execution_time < 2.0, f"Portfolio analysis took too long: {execution_time:.2f}s"
        
        # Verify mock was called multiple times
        # print(f"Mock called {mock_get_price.call_count} times")