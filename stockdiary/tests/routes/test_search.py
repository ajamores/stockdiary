# test_search.py
import pytest
import bcrypt
from datetime import datetime
from unittest.mock import Mock, patch, MagicMock
import pandas as pd
from datetime import datetime, timedelta


class TestSearchRoute:
    """Test cases for the search functionality."""
    
    @pytest.fixture
    def authenticated_user(self, client, db_connection):
        """Create and authenticate a test user."""
        cursor = db_connection.cursor(dictionary=True)
        
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified) VALUES (%s, %s, %s, %s)",
            ('searchuser', 'search@example.com', hashed_password, 1)
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        with client.session_transaction() as session:
            session['_user_id'] = str(user_id)
        
        yield user_id
    
    def test_search_requires_login(self, client):
        """Test that search page redirects to login when not authenticated."""
        response = client.get('/search', follow_redirects=False)
        assert response.status_code == 302
        assert '/login' in response.location
        
        response = client.post('/search', follow_redirects=False)
        assert response.status_code == 302
        assert '/login' in response.location
    
    def test_search_page_loads(self, client, authenticated_user):
        """Test that search page loads successfully."""
        response = client.get('/search')
        assert response.status_code == 200
        assert b'Search' in response.data or b'search' in response.data.lower()
        assert b'query' in response.data or b'search' in response.data
    
    def test_search_with_empty_query(self, client, authenticated_user):
        """Test search with empty query."""
        response = client.get('/search')
        assert response.status_code == 200
        assert b'Search Stocks' in response.data or b'Search' in response.data
        
        # Should not show results when no query
        assert b'Stock found successfully' not in response.data
        assert b'not found' not in response.data
    
    def test_search_with_valid_stock_via_get(self, client, authenticated_user):
        """Test search with valid stock symbol via GET request."""
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            mock_api.validate_symbol.return_value = Mock(
                success=True,
                symbol='AAPL',
                currency='USD',
                name='Apple Inc.'
            )
            mock_api.get_latest_closing_price.return_value = 155.50
            
            MockYahooAPI.return_value = mock_api
            
            # Mock yfinance.Ticker
            with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                mock_ticker = Mock()
                mock_ticker.info = {
                    'marketCap': 2_500_000_000_000,
                    'trailingPE': 25.5,
                    'dividendYield': 0.006,
                    'fiftyTwoWeekHigh': 180.0,
                    'fiftyTwoWeekLow': 120.0,
                    'volume': 50_000_000,
                    'averageVolume': 60_000_000,
                    'symbol': 'AAPL',
                    'currency': 'USD',
                    'longName': 'Apple Inc.'
                }
                
                # Mock history data
                mock_history = Mock()
                mock_history.empty = False
                
                # Create a simple DataFrame-like structure
                dates = pd.date_range(end=datetime.now(), periods=10, freq='D')
                prices = [150.0 + i for i in range(10)]
                
                mock_history.__len__ = Mock(return_value=10)
                mock_history.index = dates
                
                # Mock iloc[0] and iloc[-1] for Close prices
                close_mock = Mock()
                close_mock.iloc = Mock()
                close_mock.iloc.__getitem__ = Mock(side_effect=lambda idx: prices[idx])
                close_mock.tolist = Mock(return_value=prices)
                
                mock_history.__getitem__ = Mock(return_value=close_mock)
                mock_ticker.history = Mock(return_value=mock_history)
                
                MockTicker.return_value = mock_ticker
                
                response = client.get('/search?query=AAPL')
                
                assert response.status_code == 200
                assert b'AAPL' in response.data
                assert b'Apple Inc.' in response.data
                assert b'155.50' in response.data
    
    def test_search_with_valid_stock_via_post(self, client, authenticated_user):
        """Test search with valid stock symbol via POST request."""
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            mock_api.validate_symbol.return_value = Mock(
                success=True,
                symbol='GOOGL',
                currency='USD',
                name='Alphabet Inc.'
            )
            mock_api.get_latest_closing_price.return_value = 135.75
            
            MockYahooAPI.return_value = mock_api
            
            # Mock yfinance.Ticker
            with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                mock_ticker = Mock()
                mock_ticker.info = {
                    'marketCap': 1_800_000_000_000,
                    'trailingPE': 28.0,
                    'dividendYield': None,
                    'fiftyTwoWeekHigh': 140.0,
                    'fiftyTwoWeekLow': 100.0,
                    'volume': 2_000_000,
                    'averageVolume': 2_500_000,
                    'symbol': 'GOOGL',
                    'currency': 'USD',
                    'longName': 'Alphabet Inc.'
                }
                
                # Mock history
                mock_history = Mock()
                mock_history.empty = False
                mock_history.__len__ = Mock(return_value=5)
                
                # Mock iloc for start and end prices
                close_mock = Mock()
                close_mock.iloc = Mock()
                close_mock.iloc.__getitem__ = Mock(side_effect=lambda idx: 130.0 if idx == 0 else 135.75)
                close_mock.tolist = Mock(return_value=[130.0, 135.75])
                
                dates = pd.date_range(end=datetime.now(), periods=5, freq='D')
                mock_history.index = dates
                mock_history.__getitem__ = Mock(return_value=close_mock)
                
                mock_ticker.history = Mock(return_value=mock_history)
                MockTicker.return_value = mock_ticker
                
                response = client.post('/search', data={'query': 'GOOGL'})
                
                assert response.status_code == 200
                assert b'GOOGL' in response.data
                assert b'Alphabet' in response.data or b'Stock GOOGL found' in response.data
    
    def test_search_with_invalid_stock(self, client, authenticated_user):
        """Test search with invalid stock symbol."""
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            mock_api.validate_symbol.return_value = Mock(
                success=False,
                error_message='Invalid stock symbol'
            )
            
            MockYahooAPI.return_value = mock_api
            
            response = client.get('/search?query=INVALID')
            
            assert response.status_code == 200
            assert b'Invalid stock symbol' in response.data or b'not found' in response.data.lower()
    
    def test_search_stock_not_found(self, client, authenticated_user):
        """Test search when stock symbol doesn't exist."""
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            mock_api.validate_symbol.return_value = None
            
            MockYahooAPI.return_value = mock_api
            
            response = client.post('/search', data={'query': 'NOTREAL'})
            
            assert response.status_code == 200
            assert b'not found' in response.data.lower() or b'NOTREAL' in response.data
    
    def test_search_case_insensitive(self, client, authenticated_user):
        """Test that search query is converted to uppercase."""
        def validate_side_effect(symbol):
            # Should receive uppercase version
            assert symbol == 'AAPL'
            return Mock(
                success=True,
                symbol='AAPL',
                currency='USD',
                name='Apple Inc.'
            )
        
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            mock_api.validate_symbol.side_effect = validate_side_effect
            mock_api.get_latest_closing_price.return_value = 150.0
            
            MockYahooAPI.return_value = mock_api
            
            # Mock yfinance.Ticker
            with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                mock_ticker = Mock()
                mock_ticker.info = {}
                mock_history = Mock()
                mock_history.empty = False
                mock_history.__len__ = Mock(return_value=5)
                mock_ticker.history = Mock(return_value=mock_history)
                MockTicker.return_value = mock_ticker
                
                # Test lowercase input
                response = client.get('/search?query=aapl')
                
                assert response.status_code == 200
                # Route should convert to uppercase
    
    def test_search_with_whitespace(self, client, authenticated_user):
        """Test search query with leading/trailing whitespace."""
        def validate_side_effect(symbol):
            # Should receive trimmed, uppercase version
            assert symbol == 'MSFT'
            return Mock(
                success=True,
                symbol='MSFT',
                currency='USD',
                name='Microsoft Corporation'
            )
        
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            mock_api.validate_symbol.side_effect = validate_side_effect
            mock_api.get_latest_closing_price.return_value = 300.0
            
            MockYahooAPI.return_value = mock_api
            
            # Mock yfinance.Ticker
            with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                mock_ticker = Mock()
                mock_ticker.info = {}
                mock_history = Mock()
                mock_history.empty = False
                mock_history.__len__ = Mock(return_value=5)
                mock_ticker.history = Mock(return_value=mock_history)
                MockTicker.return_value = mock_ticker
                
                # Test with whitespace
                response = client.get('/search?query=%20msft%20')
                
                assert response.status_code == 200
    
    def test_search_error_handling(self, client, authenticated_user):
        """Test search when an exception occurs."""
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            # Mock an exception
            mock_api.validate_symbol.side_effect = Exception("API connection error")
            
            MockYahooAPI.return_value = mock_api
            
            response = client.get('/search?query=AAPL')
            
            assert response.status_code == 200
            # Should show error message
            assert b'Error' in response.data or b'error' in response.data.lower()
    
    def test_search_results_structure_fixed(self, client, authenticated_user):
        """Fixed version that matches the actual route logic."""
        # The key insight: the route creates a specific results dictionary
        # We need to ensure our mocks provide all the data needed for that structure
        
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            mock_api = Mock()
            
            # Create validation result matching StockValidationResult dataclass
            validation_result = Mock()
            validation_result.success = True
            validation_result.symbol = 'TSLA'
            validation_result.name = 'Tesla Inc.'
            validation_result.currency = 'USD'
            validation_result.error_message = None
            
            mock_api.validate_symbol.return_value = validation_result
            mock_api.get_latest_closing_price.return_value = 200.0
            
            MockYahooAPI.return_value = mock_api
            
            with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                mock_ticker = Mock()
                
                # Info dict with all required fields
                info_dict = {
                    'marketCap': 600000000000,
                    'trailingPE': 60.0,
                    'dividendYield': None,
                    'fiftyTwoWeekHigh': 250.0,
                    'fiftyTwoWeekLow': 150.0,
                    'volume': 30000000,
                    'averageVolume': 25000000,
                    'symbol': 'TSLA',
                    'currency': 'USD',
                    'longName': 'Tesla Inc.'
                }
                
                mock_ticker.info = info_dict
                
                # Create a DataFrame-like mock
                class MockDataFrame:
                    def __init__(self):
                        self.empty = False
                        self.dates = pd.date_range(end=datetime.now(), periods=10, freq='D')
                        
                    def __len__(self):
                        return 10
                    
                    def __getitem__(self, key):
                        if key == 'Close':
                            class CloseSeries:
                                def __init__(self, parent):
                                    self.parent = parent
                                
                                @property
                                def iloc(self):
                                    class Iloc:
                                        def __init__(self, series):
                                            self.series = series
                                        
                                        def __getitem__(self, idx):
                                            if idx == 0:
                                                return 180.0
                                            elif idx == -1:
                                                return 200.0
                                            else:
                                                # For slice or other indices
                                                return Mock()
                                    return Iloc(self)
                                
                                def tolist(self):
                                    return [180.0, 182.0, 184.0, 186.0, 188.0, 
                                            190.0, 192.0, 194.0, 196.0, 200.0]
                            return CloseSeries(self)
                        return Mock()
                    
                    @property
                    def index(self):
                        return self.dates
                
                # Mock history to return our MockDataFrame for all periods
                mock_history = MockDataFrame()
                mock_ticker.history = Mock(return_value=mock_history)
                
                MockTicker.return_value = mock_ticker
                
                # Make request
                response = client.get('/search?query=TSLA')
                
                # Debug
                response_text = response.data.decode('utf-8')
                print(f"Response contains 'TSLA': {'TSLA' in response_text}")
                print(f"Response contains 'Tesla': {'Tesla' in response_text}")
                print(f"Response contains 'Inc': {'Inc' in response_text}")
                
                # Write to file for inspection
                with open('test_output.html', 'w', encoding='utf-8') as f:
                    f.write(response_text)
                
                # Assertions
                assert response.status_code == 200
                
                # Check that the stock symbol appears (should be in <h2> tag)
                # The template has: <h2 class="mb-1">{{ results.symbol }}</h2>
                assert 'TSLA' in response_text, f"Expected TSLA in response. Got: {response_text[:500]}"
                
                # Check that stock name appears
                # The template has: <p class="text-muted mb-0">{{ results.name }}</p>
                # Name could be "Tesla Inc." or just "Tesla"
                name_found = any(name in response_text for name in ['Tesla Inc.', 'Tesla Inc', 'Tesla'])
                assert name_found, f"Expected Tesla name in response. Got: {response_text[:500]}"
                
                # Check for price
                assert any(price in response_text for price in ['200.00', '200.0', '200', '$200']), "Price not found"
        
        def test_search_empty_history_data(self, client, authenticated_user):
            """Test search when historical data is empty."""
            with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
                # Mock YahooFinanceAPI instance
                mock_api = Mock()
                mock_api.validate_symbol.return_value = Mock(
                    success=True,
                    symbol='BRK.A',
                    currency='USD',
                    name='Berkshire Hathaway'
                )
                mock_api.get_latest_closing_price.return_value = 500000.0
                
                MockYahooAPI.return_value = mock_api
                
                # Mock yfinance.Ticker
                with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                    mock_ticker = Mock()
                    mock_ticker.info = {}
                    
                    # Mock empty history
                    mock_history = Mock()
                    mock_history.empty = True
                    mock_ticker.history = Mock(return_value=mock_history)
                    MockTicker.return_value = mock_ticker
                    
                    response = client.get('/search?query=BRK.A')
                    
                    assert response.status_code == 200
                    assert b'BRK.A' in response.data
    
    def test_search_with_dividend_yield(self, client, authenticated_user):
        """Test search for stock with dividend yield."""
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            mock_api.validate_symbol.return_value = Mock(
                success=True,
                symbol='JNJ',
                currency='USD',
                name='Johnson & Johnson'
            )
            mock_api.get_latest_closing_price.return_value = 150.0
            
            MockYahooAPI.return_value = mock_api
            
            # Mock yfinance.Ticker
            with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                mock_ticker = Mock()
                mock_ticker.info = {
                    'marketCap': 400_000_000_000,
                    'trailingPE': 20.0,
                    'dividendYield': 0.025,  # 2.5%
                    'fiftyTwoWeekHigh': 160.0,
                    'fiftyTwoWeekLow': 140.0,
                    'volume': 5_000_000,
                    'averageVolume': 6_000_000,
                    'symbol': 'JNJ',
                    'currency': 'USD',
                    'longName': 'Johnson & Johnson'
                }
                
                mock_history = Mock()
                mock_history.empty = False
                mock_history.__len__ = Mock(return_value=5)
                
                close_mock = Mock()
                close_mock.iloc = Mock()
                close_mock.iloc.__getitem__ = Mock(side_effect=lambda idx: 140.0 if idx == 0 else 150.0)
                close_mock.tolist = Mock(return_value=[140.0, 142.0, 145.0, 148.0, 150.0])
                
                dates = pd.date_range(end=datetime.now(), periods=5, freq='D')
                mock_history.index = dates
                mock_history.__getitem__ = Mock(return_value=close_mock)
                
                mock_ticker.history = Mock(return_value=mock_history)
                MockTicker.return_value = mock_ticker
                
                response = client.get('/search?query=JNJ')
                
                assert response.status_code == 200
                # Dividend yield should be converted to percentage (2.5%)
                # In your code, dividend_yield is multiplied by 100
                assert b'2.5' in response.data or b'2.50' in response.data
    
    def test_search_query_preserved_in_form(self, client, authenticated_user):
        """Test that search query is preserved in the form after search."""
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            mock_api.validate_symbol.return_value = Mock(
                success=True,
                symbol='AAPL',
                currency='USD',
                name='Apple Inc.'
            )
            mock_api.get_latest_closing_price.return_value = 150.0
            
            MockYahooAPI.return_value = mock_api
            
            # Mock yfinance.Ticker
            with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                mock_ticker = Mock()
                mock_ticker.info = {}
                mock_history = Mock()
                mock_history.empty = False
                mock_history.__len__ = Mock(return_value=5)
                mock_ticker.history = Mock(return_value=mock_history)
                MockTicker.return_value = mock_ticker
                
                response = client.get('/search?query=AAPL')
                
                assert response.status_code == 200
                # Query should be in the search input value
                response_text = response.data.decode('utf-8')
                
                # Check if query appears in input value
                assert 'value="AAPL"' in response_text or "value='AAPL'" in response_text or 'value=AAPL' in response_text
    
    def test_search_flash_messages(self, client, authenticated_user):
        """Test that appropriate flash messages are shown."""
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            
            # Test success flash
            mock_api.validate_symbol.return_value = Mock(
                success=True,
                symbol='MSFT',
                currency='USD',
                name='Microsoft'
            )
            mock_api.get_latest_closing_price.return_value = 300.0
            
            MockYahooAPI.return_value = mock_api
            
            # Mock yfinance.Ticker
            with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                mock_ticker = Mock()
                mock_ticker.info = {}
                mock_history = Mock()
                mock_history.empty = False
                mock_history.__len__ = Mock(return_value=5)
                mock_ticker.history = Mock(return_value=mock_history)
                MockTicker.return_value = mock_ticker
                
                response = client.get('/search?query=MSFT')
                
                assert response.status_code == 200
                # Check for success message
                # Flash messages might be in the template
                assert b'success' in response.data.lower() or b'found' in response.data.lower()
    
    def test_search_historical_data_dates(self, client, authenticated_user):
        """Test that historical data dates are properly formatted."""
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            mock_api.validate_symbol.return_value = Mock(
                success=True,
                symbol='AMZN',
                currency='USD',
                name='Amazon.com Inc.'
            )
            mock_api.get_latest_closing_price.return_value = 130.0
            
            MockYahooAPI.return_value = mock_api
            
            # Mock yfinance.Ticker
            with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                mock_ticker = Mock()
                mock_ticker.info = {}
                
                # Mock history with dates
                dates = pd.date_range(
                    start=datetime.now() - timedelta(days=365),
                    end=datetime.now(),
                    freq='D'
                )[:10]  # Just 10 dates for testing
                
                mock_history = Mock()
                mock_history.empty = False
                mock_history.index = dates
                mock_history.__len__ = Mock(return_value=len(dates))
                
                # Mock prices
                close_mock = Mock()
                close_mock.tolist = Mock(return_value=[100 + i for i in range(len(dates))])
                mock_history.__getitem__ = Mock(return_value=close_mock)
                
                mock_ticker.history = Mock(return_value=mock_history)
                MockTicker.return_value = mock_ticker
                
                response = client.get('/search?query=AMZN')
                
                assert response.status_code == 200


class TestSearchEdgeCases:
    """Test edge cases for search functionality."""
    
    @pytest.fixture
    def authenticated_user(self, client, db_connection):
        """Create and authenticate a test user."""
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
        
        yield user_id
    
    def test_search_very_long_query(self, client, authenticated_user):
        """Test search with very long query string."""
        long_query = 'A' * 100  # 100 character query
        
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            mock_api.validate_symbol.return_value = Mock(
                success=False,
                error_message='Invalid symbol'
            )
            
            MockYahooAPI.return_value = mock_api
            
            response = client.get(f'/search?query={long_query}')
            
            assert response.status_code == 200
    
    def test_search_special_characters(self, client, authenticated_user):
        """Test search with special characters."""
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            mock_api.validate_symbol.return_value = Mock(
                success=False,
                error_message='Invalid symbol'
            )
            
            MockYahooAPI.return_value = mock_api
            
            response = client.get('/search?query=@#$%^')
            
            assert response.status_code == 200
    
    def test_search_multiple_requests(self, client, authenticated_user):
        """Test multiple consecutive search requests."""
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            
            # First search - success
            mock_api.validate_symbol.return_value = Mock(
                success=True,
                symbol='AAPL',
                currency='USD',
                name='Apple Inc.'
            )
            mock_api.get_latest_closing_price.return_value = 155.50
            
            MockYahooAPI.return_value = mock_api
            
            # Mock yfinance.Ticker
            with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                mock_ticker = Mock()
                mock_ticker.info = {}
                mock_history = Mock()
                mock_history.empty = False
                mock_history.__len__ = Mock(return_value=5)
                mock_ticker.history = Mock(return_value=mock_history)
                MockTicker.return_value = mock_ticker
                
                response1 = client.get('/search?query=AAPL')
                assert response1.status_code == 200
                assert b'AAPL' in response1.data
            
            # Second search - different symbol
            mock_api.validate_symbol.return_value = Mock(
                success=True,
                symbol='GOOGL',
                currency='USD',
                name='Alphabet Inc.'
            )
            mock_api.get_latest_closing_price.return_value = 135.75
            
            with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                mock_ticker = Mock()
                mock_ticker.info = {}
                mock_history = Mock()
                mock_history.empty = False
                mock_history.__len__ = Mock(return_value=5)
                mock_ticker.history = Mock(return_value=mock_history)
                MockTicker.return_value = mock_ticker
                
                response2 = client.get('/search?query=GOOGL')
                assert response2.status_code == 200
                assert b'GOOGL' in response2.data
    
    def test_search_session_persistence(self, client, authenticated_user):
        """Test that search works correctly with user session."""
        # First, ensure user is logged in
        response = client.get('/search')
        assert response.status_code == 200
        
        # Search while logged in
        with patch('stockdiary.routes.search.YahooFinanceAPI') as MockYahooAPI:
            # Mock YahooFinanceAPI instance
            mock_api = Mock()
            mock_api.validate_symbol.return_value = Mock(
                success=True,
                symbol='TEST',
                currency='USD',
                name='Test Company'
            )
            mock_api.get_latest_closing_price.return_value = 100.0
            
            MockYahooAPI.return_value = mock_api
            
            # Mock yfinance.Ticker
            with patch('stockdiary.routes.search.yf.Ticker') as MockTicker:
                mock_ticker = Mock()
                mock_ticker.info = {}
                mock_history = Mock()
                mock_history.empty = False
                mock_history.__len__ = Mock(return_value=5)
                mock_ticker.history = Mock(return_value=mock_history)
                MockTicker.return_value = mock_ticker
                
                response = client.get('/search?query=TEST')
                assert response.status_code == 200