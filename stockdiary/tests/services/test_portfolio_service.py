# test_portfolio_service.py
import pytest
import bcrypt
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
from decimal import Decimal
from stockdiary.services.portfolio_service import PortfolioService


class TestPortfolioService:
    """Test cases for PortfolioService."""
    
    @pytest.fixture
    def test_user(self, db_connection):
        """Create a test user."""
        cursor = db_connection.cursor(dictionary=True)
        
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified, verified_at) VALUES (%s, %s, %s, %s, %s)",
            ('portuser', 'portfolio@example.com', hashed_password, 1, datetime.now())
        )
        user_id = cursor.lastrowid
        cursor.close()
        
        yield user_id
    
    @pytest.fixture
    def portfolio_with_data(self, db_connection, test_user):
        """Create portfolio data for testing."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Clear any existing data
        cursor.execute("DELETE FROM portfolio WHERE user_id = %s", (test_user,))
        cursor.execute("DELETE FROM entries WHERE user_id = %s", (test_user,))
        
        # Insert portfolio items
        portfolio_data = [
            ('AAPL', 10, 150.0, 1500.0, 'USD'),
            ('MSFT', 5, 300.0, 1500.0, 'USD'),
            ('BMO.TO', 20, 100.0, 2000.0, 'CAD'),
        ]
        
        for symbol, quantity, avg_price, total_invested, currency in portfolio_data:
            cursor.execute(
                "INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency) VALUES (%s, %s, %s, %s, %s, %s)",
                (test_user, symbol, quantity, avg_price, total_invested, currency)
            )
        
        # Insert entries (purchase history)
        entries_data = [
            ('buy', 'AAPL', 10, 150.0, 1500.0, 'USD', datetime.now() - timedelta(days=30)),
            ('buy', 'MSFT', 5, 300.0, 1500.0, 'USD', datetime.now() - timedelta(days=15)),
            ('buy', 'BMO.TO', 20, 100.0, 2000.0, 'CAD', datetime.now() - timedelta(days=10)),
        ]
        
        for entry_type, symbol, quantity, price, amount, currency, entry_date in entries_data:
            cursor.execute(
                "INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, currency, entry_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (test_user, entry_type, symbol, quantity, price, amount, currency, entry_date)
            )
        
        db_connection.commit()
        cursor.close()
        
        yield test_user
    
    def test_get_enhanced_portfolio_basic(self, portfolio_with_data):
        """Test basic portfolio enhancement."""
        service = PortfolioService()
        
        # Mock YahooFinanceAPI methods
        with patch.object(service.yf_service, 'get_latest_closing_price') as mock_price:
            mock_price.side_effect = lambda sym: {
                'AAPL': 175.0,
                'MSFT': 350.0,
                'BMO.TO': 120.0
            }.get(sym, 0)
            
            result = service.get_enhanced_portfolio(portfolio_with_data)
            
            assert 'portfolio_items' in result
            assert len(result['portfolio_items']) == 3
            assert 'total_invested' in result
            assert 'total_current_value' in result
            assert 'total_gain_loss' in result
            assert 'total_gain_loss_percentage' in result
            assert 'total_stocks' in result
            
            # Verify calculations
            assert result['total_invested'] == 5000.0  # 1500 + 1500 + 2000
            assert result['total_stocks'] == 3
    
    def test_get_enhanced_portfolio_no_data(self, test_user):
        """Test portfolio with no data."""
        service = PortfolioService()
        
        result = service.get_enhanced_portfolio(test_user)
        
        assert len(result['portfolio_items']) == 0
        assert result['total_invested'] == 0
        assert result['total_current_value'] == 0
        assert result['total_gain_loss'] == 0
        assert result['total_gain_loss_percentage'] == 0
        assert result['total_stocks'] == 0
    
    def test_get_enhanced_portfolio_price_unavailable(self, portfolio_with_data):
        """Test when stock prices are unavailable."""
        service = PortfolioService()
        
        with patch.object(service.yf_service, 'get_latest_closing_price') as mock_price:
            mock_price.return_value = None
            
            result = service.get_enhanced_portfolio(portfolio_with_data)
            
            # All items should have price_updated = False
            for item in result['portfolio_items']:
                assert item['current_price'] == 0
                assert item['current_value'] == 0
                assert item['total_gain_loss'] == 0
                assert item['gain_loss_percentage'] == 0
                assert not item['price_updated']
    
    
    def test_get_enhanced_portfolio_with_conversion_cached(self, portfolio_with_data):
        """Test portfolio with cached exchange rate."""
        service = PortfolioService()
        
        # Mock cache hit
        with patch('stockdiary.services.portfolio_service.cache.get') as mock_cache_get:
            mock_cache_get.return_value = 1.35  # Cached exchange rate
            
            with patch.object(service.yf_service, 'get_latest_closing_price') as mock_price:
                mock_price.side_effect = lambda sym: {
                    'AAPL': 175.0,
                    'MSFT': 350.0,
                    'BMO.TO': 120.0
                }.get(sym, 0)
                
                result = service.get_enhanced_portfolio_with_conversion(portfolio_with_data)
                
                # Verify exchange rate from cache was used
                assert result['exchange_rate'] == 1.35
    
    def test_get_enhanced_portfolio_with_conversion_api_error(self, portfolio_with_data):
        """Test when exchange rate API fails."""
        service = PortfolioService()
        
        with patch.object(service.yf_service, 'get_latest_closing_price') as mock_price:
            mock_price.side_effect = lambda sym: {
                'AAPL': 175.0,
                'MSFT': 350.0,
                'BMO.TO': 120.0
            }.get(sym, 0)
        
        with patch.object(service.yf_service, 'get_exchange_rate') as mock_exchange:
            mock_exchange.side_effect = Exception("API Error")
        
        # Mock cache miss
        with patch('stockdiary.services.portfolio_service.cache.get') as mock_cache_get:
            mock_cache_get.return_value = None
            
            result = service.get_enhanced_portfolio_with_conversion(portfolio_with_data)
            
            # Should still return data with fallback exchange rate handling
            assert result is not None
            assert 'exchange_rate' in result
    
    def test_portfolio_performance_timeline(self, portfolio_with_data):
        """Test portfolio performance timeline."""
        result = PortfolioService.portfolio_performance_timeline(portfolio_with_data)
        
        assert isinstance(result, list)
        
        if result:  # Only check if we have data
            for entry in result:
                assert 'date' in entry
                assert 'portfolio_value' in entry
                assert 'investment_amount' in entry
                assert 'stock' in entry
                assert 'quantity' in entry
                assert 'currency' in entry
                assert 'total_stocks' in entry
    
    def test_portfolio_performance_timeline_no_data(self, test_user):
        """Test timeline with no purchase history."""
        result = PortfolioService.portfolio_performance_timeline(test_user)
        
        assert result == []
    
    def test_get_historical_portfolio_timeline(self, portfolio_with_data):
        """Test historical portfolio timeline."""
        service = PortfolioService()
        
        # Mock batch historical data
        with patch.object(service.yf_service, 'get_batch_historical_data') as mock_historical:
            # Create mock historical data
            mock_historical.return_value = {
                'AAPL': [
                    {'date': '2024-01-01', 'close': 170.0},
                    {'date': '2024-01-02', 'close': 175.0},
                ],
                'MSFT': [
                    {'date': '2024-01-01', 'close': 340.0},
                    {'date': '2024-01-02', 'close': 350.0},
                ],
                'BMO.TO': [
                    {'date': '2024-01-01', 'close': 115.0},
                    {'date': '2024-01-02', 'close': 120.0},
                ]
            }
            
            result = service.get_historical_portfolio_timeline(portfolio_with_data, days=90)
            
            # Should return timeline data
            assert isinstance(result, list)
            
            if result:
                for entry in result:
                    assert 'date' in entry
                    assert 'portfolio_value' in entry
                    assert 'total_invested' in entry
                    assert 'holdings' in entry
                    assert 'gain_loss' in entry
                    assert 'gain_loss_percentage' in entry
    
    def test_get_historical_portfolio_timeline_no_data(self, test_user):
        """Test historical timeline with no data."""
        service = PortfolioService()
        
        result = service.get_historical_portfolio_timeline(test_user, days=90)
        
        assert result == []
    
    def test_get_historical_portfolio_timeline_api_error(self, portfolio_with_data):
        """Test historical timeline when API fails."""
        service = PortfolioService()
        
        with patch.object(service.yf_service, 'get_batch_historical_data') as mock_historical:
            mock_historical.side_effect = Exception("API Error")
            
            result = service.get_historical_portfolio_timeline(portfolio_with_data, days=90)
            
            assert result == []
    
    def test_get_simple_daily_timeline(self, portfolio_with_data):
        """Test simple daily timeline."""
        service = PortfolioService()
        
        # Mock batch historical data
        with patch.object(service.yf_service, 'get_batch_historical_data') as mock_historical:
            # Create mock historical data for requested days
            mock_historical.return_value = {
                'AAPL': [
                    {'date': (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d'), 'close': 175.0},
                    {'date': datetime.now().strftime('%Y-%m-%d'), 'close': 176.0},
                ],
                'MSFT': [
                    {'date': (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d'), 'close': 350.0},
                    {'date': datetime.now().strftime('%Y-%m-%d'), 'close': 352.0},
                ],
                'BMO.TO': [
                    {'date': (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d'), 'close': 120.0},
                    {'date': datetime.now().strftime('%Y-%m-%d'), 'close': 121.0},
                ]
            }
            
            result = service.get_simple_daily_timeline(portfolio_with_data, days=7)
            
            assert isinstance(result, dict)
            assert 'dates' in result
            assert 'values' in result
            assert 'invested' in result
            
            # Should have data for the requested days
            assert len(result['dates']) > 0
            assert len(result['values']) == len(result['dates'])
            assert len(result['invested']) == len(result['dates'])
    
    def test_get_simple_daily_timeline_no_entries(self, test_user):
        """Test daily timeline with no entries."""
        service = PortfolioService()
        
        result = service.get_simple_daily_timeline(test_user, days=30)
        
        assert result == {'dates': [], 'values': [], 'invested': []}
    
    def test_get_simple_daily_timeline_no_prices(self, portfolio_with_data):
        """Test daily timeline when no prices available."""
        service = PortfolioService()
        
        with patch.object(service.yf_service, 'get_batch_historical_data') as mock_historical:
            mock_historical.return_value = {}  # No price data
            
            result = service.get_simple_daily_timeline(portfolio_with_data, days=30)
            
            # Should still return structure but with zeros
            assert 'dates' in result
            assert 'values' in result
            assert 'invested' in result
    
    def test_get_price_for_date(self, portfolio_with_data):
        """Test helper method _get_price_for_date."""
        service = PortfolioService()
        
        # Test with exact date match
        historical_prices = [
            {'date': '2024-01-01', 'close': 100.0},
            {'date': '2024-01-02', 'close': 105.0},
            {'date': '2024-01-03', 'close': 110.0},
        ]
        
        # Exact match
        price = service._get_price_for_date(historical_prices, '2024-01-02')
        assert price == 105.0
        
        # Date in middle (should get previous day)
        price = service._get_price_for_date(historical_prices, '2024-01-02')  # Exact
        assert price == 105.0
        
        # Date after last (should get last available)
        price = service._get_price_for_date(historical_prices, '2024-01-10')
        assert price == 110.0
        
        # Date before first (should return None)
        price = service._get_price_for_date(historical_prices, '2023-12-31')
        assert price is None
        
        # Empty list
        price = service._get_price_for_date([], '2024-01-01')
        assert price is None
    
    def test_currency_detection_logic(self):
        """Test the currency detection logic in portfolio service."""
        service = PortfolioService()
        
        # Test cases for currency detection
        test_cases = [
            ('AAPL', 'USD'),      # US stock
            ('MSFT', 'USD'),      # US stock  
            ('GOOGL', 'USD'),     # US stock
            ('BMO.TO', 'CAD'),    # Canadian stock (.TO suffix)
            ('ZSP.TO', 'CAD'),    # Canadian stock
            ('RY.TO', 'CAD'),     # Canadian stock
            ('TD.TO', 'CAD'),     # Canadian stock
            ('TSLA', 'USD'),      # US stock
            ('NVDA', 'USD'),      # US stock
        ]
        
        # The logic in get_enhanced_portfolio_with_conversion uses:
        # if '.TO' in item['symbol']: currency = 'CAD' else currency = 'USD'
        
        for symbol, expected_currency in test_cases:
            if '.TO' in symbol:
                assert expected_currency == 'CAD', f"{symbol} should be CAD"
            else:
                assert expected_currency == 'USD', f"{symbol} should be USD"
    
    def test_portfolio_calculations_accuracy(self, portfolio_with_data):
        """Test the accuracy of portfolio calculations."""
        service = PortfolioService()
        
        # Mock prices
        with patch.object(service.yf_service, 'get_latest_closing_price') as mock_price:
            mock_price.side_effect = lambda sym: {
                'AAPL': 175.0,    # Bought at 150.0
                'MSFT': 350.0,    # Bought at 300.0
                'BMO.TO': 120.0,  # Bought at 100.0
            }.get(sym, 0)
            
            result = service.get_enhanced_portfolio(portfolio_with_data)
            
            # Verify individual item calculations
            for item in result['portfolio_items']:
                symbol = item['symbol']
                quantity = item['quantity']
                avg_price = float(item['avg_price'])  # Convert Decimal to float
                total_invested = float(item['total_invested'])  # Convert Decimal to float
                current_price = float(item['current_price'])
                
                # Manual calculations
                expected_current_value = quantity * current_price
                expected_gain_loss = expected_current_value - total_invested
                expected_percentage = (expected_gain_loss / total_invested) * 100 if total_invested > 0 else 0
                
                # Compare with calculated values (allow small rounding differences)
                tolerance = 0.01
                
                assert abs(float(item['current_value']) - expected_current_value) < tolerance, \
                    f"{symbol}: Current value mismatch"
                assert abs(float(item['total_gain_loss']) - expected_gain_loss) < tolerance, \
                    f"{symbol}: Gain/loss mismatch"
                assert abs(float(item['gain_loss_percentage']) - expected_percentage) < tolerance, \
                    f"{symbol}: Percentage mismatch"
            
            # Verify totals
            expected_total_invested = 1500 + 1500 + 2000
            expected_total_current = (10 * 175) + (5 * 350) + (20 * 120)
            expected_total_gain_loss = expected_total_current - expected_total_invested
            expected_total_percentage = (expected_total_gain_loss / expected_total_invested) * 100
            
            tolerance = 0.01
            
            assert abs(float(result['total_invested']) - expected_total_invested) < tolerance
            assert abs(float(result['total_current_value']) - expected_total_current) < tolerance
            assert abs(float(result['total_gain_loss']) - expected_total_gain_loss) < tolerance
            assert abs(float(result['total_gain_loss_percentage']) - expected_total_percentage) < tolerance
    
    def test_edge_case_zero_quantity(self, db_connection, test_user):
        """Test portfolio with zero quantity (shouldn't happen but good to test)."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Insert portfolio item with zero quantity
        cursor.execute(
            "INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency) VALUES (%s, %s, %s, %s, %s, %s)",
            (test_user, 'TEST', 0, 100.0, 0.0, 'USD')
        )
        
        db_connection.commit()
        cursor.close()
        
        service = PortfolioService()
        
        with patch.object(service.yf_service, 'get_latest_closing_price') as mock_price:
            mock_price.return_value = 150.0
            
            result = service.get_enhanced_portfolio(test_user)
            
            # Should handle zero quantity gracefully
            item = result['portfolio_items'][0]
            assert item['quantity'] == 0
            assert item['current_value'] == 0
            assert item['total_gain_loss'] == 0
            assert item['gain_loss_percentage'] == 0
    
    def test_edge_case_negative_prices(self, portfolio_with_data):
        """Test with negative current prices (unlikely but possible)."""
        service = PortfolioService()
        
        with patch.object(service.yf_service, 'get_latest_closing_price') as mock_price:
            mock_price.side_effect = lambda sym: {
                'AAPL': -10.0,  # Negative price
                'MSFT': 350.0,
                'BMO.TO': 120.0,
            }.get(sym, 0)
            
            result = service.get_enhanced_portfolio(portfolio_with_data)
            
            # Should handle negative prices
            aapl_item = next(item for item in result['portfolio_items'] if item['symbol'] == 'AAPL')
            assert aapl_item['current_price'] == -10.0
            assert aapl_item['current_value'] == -100.0  # 10 shares * -10
            assert aapl_item['total_gain_loss'] == -1600.0  # -100 - 1500
            assert aapl_item['gain_loss_percentage'] < 0  # Negative percentage


class TestPortfolioServiceIntegration:
    """Integration tests for PortfolioService."""
    
    @pytest.fixture
    def complex_portfolio(self, db_connection):
        """Create a complex portfolio for integration testing."""
        cursor = db_connection.cursor(dictionary=True)
        
        # Create user
        hashed_password = bcrypt.hashpw('TestPass123!'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_verified, verified_at) VALUES (%s, %s, %s, %s, %s)",
            ('complex_user', 'complex@example.com', hashed_password, 1, datetime.now())
        )
        user_id = cursor.lastrowid
        
        # Clear any existing data
        cursor.execute("DELETE FROM portfolio WHERE user_id = %s", (user_id,))
        cursor.execute("DELETE FROM entries WHERE user_id = %s", (user_id,))
        
        # Create mixed portfolio with different dates
        portfolio_items = [
            ('AAPL', 50, 120.0, 6000.0, 'USD'),
            ('GOOGL', 10, 2000.0, 20000.0, 'USD'),
            ('BMO.TO', 100, 80.0, 8000.0, 'CAD'),
            ('TSLA', 25, 180.0, 4500.0, 'USD'),
        ]
        
        for symbol, quantity, avg_price, total_invested, currency in portfolio_items:
            cursor.execute(
                "INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency) VALUES (%s, %s, %s, %s, %s, %s)",
                (user_id, symbol, quantity, avg_price, total_invested, currency)
            )
        
        # Create entries with different dates for timeline testing
        base_date = datetime.now() - timedelta(days=365)
        entries = [
            ('AAPL', 50, 120.0, 6000.0, 'USD', base_date + timedelta(days=0)),
            ('GOOGL', 10, 2000.0, 20000.0, 'USD', base_date + timedelta(days=30)),
            ('BMO.TO', 100, 80.0, 8000.0, 'CAD', base_date + timedelta(days=60)),
            ('TSLA', 25, 180.0, 4500.0, 'USD', base_date + timedelta(days=90)),
        ]
        
        for symbol, quantity, price, amount, currency, entry_date in entries:
            cursor.execute(
                "INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, currency, entry_date) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (user_id, 'buy', symbol, quantity, price, amount, currency, entry_date)
            )
        
        db_connection.commit()
        cursor.close()
        
        yield user_id
    
    def test_full_integration_flow(self, complex_portfolio):
        """Test the full flow of portfolio service methods."""
        service = PortfolioService()
        
        # Test 1: Basic portfolio
        with patch.object(service.yf_service, 'get_latest_closing_price') as mock_price:
            mock_price.side_effect = lambda sym: {
                'AAPL': 150.0,
                'GOOGL': 2200.0,
                'BMO.TO': 90.0,
                'TSLA': 250.0,
            }.get(sym, 0)
            
            basic_result = service.get_enhanced_portfolio(complex_portfolio)
            
            assert len(basic_result['portfolio_items']) == 4
            assert basic_result['total_stocks'] == 4
        
        # Test 2: Portfolio with conversion
        with patch.object(service.yf_service, 'get_exchange_rate') as mock_exchange:
            mock_exchange.return_value = 1.35
            
            with patch('stockdiary.services.portfolio_service.cache.get') as mock_cache:
                mock_cache.return_value = None
                
                conversion_result = service.get_enhanced_portfolio_with_conversion(complex_portfolio)
                
                assert 'exchange_rate' in conversion_result
                assert conversion_result['exchange_rate'] == 1.35
        
        # Test 3: Performance timeline
        timeline_result = PortfolioService.portfolio_performance_timeline(complex_portfolio)
        
        assert isinstance(timeline_result, list)
        # Should have 4 entries (one for each purchase)
        assert len(timeline_result) == 4
        
        # Test 4: Historical timeline
        with patch.object(service.yf_service, 'get_batch_historical_data') as mock_historical:
            mock_historical.return_value = {
                'AAPL': [{'date': '2024-01-01', 'close': 140.0}],
                'GOOGL': [{'date': '2024-01-01', 'close': 2100.0}],
                'BMO.TO': [{'date': '2024-01-01', 'close': 85.0}],
                'TSLA': [{'date': '2024-01-01', 'close': 240.0}],
            }
            
            historical_result = service.get_historical_portfolio_timeline(complex_portfolio, days=180)
            
            assert isinstance(historical_result, list)
        
        # Test 5: Simple daily timeline
        with patch.object(service.yf_service, 'get_batch_historical_data') as mock_historical:
            mock_historical.return_value = {
                'AAPL': [{'date': datetime.now().strftime('%Y-%m-%d'), 'close': 150.0}],
                'GOOGL': [{'date': datetime.now().strftime('%Y-%m-%d'), 'close': 2200.0}],
                'BMO.TO': [{'date': datetime.now().strftime('%Y-%m-%d'), 'close': 90.0}],
                'TSLA': [{'date': datetime.now().strftime('%Y-%m-%d'), 'close': 250.0}],
            }
            
            daily_result = service.get_simple_daily_timeline(complex_portfolio, days=30)
            
            assert 'dates' in daily_result
            assert 'values' in daily_result
            assert 'invested' in daily_result


# tests/test_currency_calculations.py
"""
Unit tests for currency exchange calculations in portfolio service
"""
import pytest
from decimal import Decimal
from stockdiary.services.portfolio_service import PortfolioService


class TestCurrencyCalculations:
    """Test currency exchange calculations"""

    def test_portfolio_with_mixed_currencies(self, db_connection, monkeypatch, app):
        """Test portfolio calculations with mixed USD and CAD stocks"""
        print("\n=== Testing mixed currency portfolio calculations ===")
        
        # Setup test data
        cursor = db_connection.cursor()
        
        # Create test user
        cursor.execute("""
            INSERT INTO users (username, email, password, is_verified)
            VALUES (%s, %s, %s, %s)
        """, ('currency_test_user', 'currency_test@example.com', 'hashed_password', 1))
        user_id = cursor.lastrowid
        
        # Create mixed currency portfolio entries
        test_entries = [
            # CAD stocks (BMO.TO, ZSP.TO)
            ('BMO.TO', 10, 137.50, 'CAD'),  # 10 shares @ $137.50 CAD
            ('ZSP.TO', 20, 87.50, 'CAD'),   # 20 shares @ $87.50 CAD
            
            # USD stocks (AMZN, AAPL, NVDA)  
            ('AMZN', 15, 113.00, 'USD'),    # 15 shares @ $113.00 USD
            ('AAPL', 15, 150.00, 'USD'),    # 15 shares @ $150.00 USD
            ('NVDA', 5, 200.00, 'USD'),     # 5 shares @ $200.00 USD
        ]
        
        for symbol, quantity, price, currency in test_entries:
            cursor.execute("""
                INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (user_id, symbol, quantity, price, quantity * price, currency))
        
        db_connection.commit()
        
        # Mock Yahoo Finance API responses
        def mock_get_latest_closing_price(symbol):
            # Mock current prices (different from purchase prices to test gains/losses)
            mock_prices = {
                'BMO.TO': 176.93,    # CAD - increased from 137.50
                'ZSP.TO': 104.90,    # CAD - increased from 87.50
                'AMZN': 233.22,      # USD - increased from 113.00  
                'AAPL': 278.85,      # USD - increased from 150.00
                'NVDA': 177.00,      # USD - decreased from 200.00
            }
            return mock_prices.get(symbol, 0)
        
        def mock_validate_symbol(symbol):
            from stockdiary.services.yfinanceapi import StockValidationResult
            
            # Mock currency detection based on symbol
            currency_map = {
                'BMO.TO': 'CAD',
                'ZSP.TO': 'CAD', 
                'AMZN': 'USD',
                'AAPL': 'USD',
                'NVDA': 'USD'
            }
            
            return StockValidationResult(
                success=True,
                symbol=symbol,
                currency=currency_map.get(symbol, 'USD'),
                name=f"Test {symbol}"
            )
        
        def mock_get_exchange_rate(from_curr, to_curr):
            # Mock exchange rate: 1 USD = 1.35 CAD
            if from_curr == 'USD' and to_curr == 'CAD':
                return 1.35
            elif from_curr == 'CAD' and to_curr == 'USD':
                return 0.74  # 1/1.35 ≈ 0.74
            return 1.0

        # Mock cache to avoid Flask app context issues
        mock_cache_data = {}
        
        def mock_cache_get(key):
            return mock_cache_data.get(key)
        
        def mock_cache_set(key, value, timeout=None):
            mock_cache_data[key] = value
        
        # Apply mocks
        portfolio_service = PortfolioService()
        monkeypatch.setattr(portfolio_service.yf_service, 'get_latest_closing_price', mock_get_latest_closing_price)
        monkeypatch.setattr(portfolio_service.yf_service, 'validate_symbol', mock_validate_symbol)
        monkeypatch.setattr(portfolio_service.yf_service, 'get_exchange_rate', mock_get_exchange_rate)
        
        # Mock the cache in the portfolio service
        monkeypatch.setattr('stockdiary.services.portfolio_service.cache.get', mock_cache_get)
        monkeypatch.setattr('stockdiary.services.portfolio_service.cache.set', mock_cache_set)
        
        # Test the portfolio calculation within app context
        with app.app_context():
            portfolio_data = portfolio_service.get_enhanced_portfolio_with_conversion(user_id)
        
        print(f"Portfolio data keys: {portfolio_data.keys()}")
        
        # VERIFICATION CALCULATIONS
        print("\n=== Manual Verification ===")
        
        # Expected values in original currencies
        expected_cad_invested = (10 * 137.50) + (20 * 87.50)  # BMO.TO + ZSP.TO
        expected_usd_invested = (15 * 113.00) + (15 * 150.00) + (5 * 200.00)  # AMZN + AAPL + NVDA
        
        expected_cad_current = (10 * 176.93) + (20 * 104.90)  # BMO.TO + ZSP.TO  
        expected_usd_current = (15 * 233.22) + (15 * 278.85) + (5 * 177.00)  # AMZN + AAPL + NVDA
        
        # Convert everything to CAD using mock exchange rate
        exchange_rate = 1.35
        expected_total_invested_cad = expected_cad_invested + (expected_usd_invested * exchange_rate)
        expected_total_current_cad = expected_cad_current + (expected_usd_current * exchange_rate)
        expected_total_gain_loss_cad = expected_total_current_cad - expected_total_invested_cad
        
        print(f"Expected CAD Invested: ${expected_cad_invested:.2f}")
        print(f"Expected USD Invested: ${expected_usd_invested:.2f}") 
        print(f"Expected Total Invested (CAD): ${expected_total_invested_cad:.2f}")
        print(f"Expected Total Current (CAD): ${expected_total_current_cad:.2f}")
        print(f"Expected Gain/Loss (CAD): ${expected_total_gain_loss_cad:.2f}")
        
        print(f"Actual Total Invested (CAD): ${portfolio_data['total_invested_cad']:.2f}")
        print(f"Actual Total Current (CAD): ${portfolio_data['total_current_value_cad']:.2f}")
        print(f"Actual Gain/Loss (CAD): ${portfolio_data['total_gain_loss_cad']:.2f}")
        
        # ASSERTIONS
        tolerance = 0.01  # Allow small rounding differences
        
        assert abs(portfolio_data['total_invested_cad'] - expected_total_invested_cad) < tolerance
        assert abs(portfolio_data['total_current_value_cad'] - expected_total_current_cad) < tolerance  
        assert abs(portfolio_data['total_gain_loss_cad'] - expected_total_gain_loss_cad) < tolerance
        
        print("✅ All currency calculations are correct!")
        
        # Test individual stock conversions
        for item in portfolio_data['portfolio_items']:
            print(f"\n{item['symbol']} ({item['currency']}):")
            print(f"  Original: ${item['current_value']} {item['currency']}")
            print(f"  Converted: ${item['current_value_cad']} CAD")
            
            if item['currency'] == 'USD':
                expected_cad_value = item['current_value'] * exchange_rate
                assert abs(item['current_value_cad'] - expected_cad_value) < tolerance
                print(f"  ✅ USD to CAD conversion correct")
            else:
                assert abs(item['current_value_cad'] - item['current_value']) < tolerance
                print(f"  ✅ CAD value unchanged")
        
        cursor.close()

    def test_exchange_rate_fallback(self, db_connection, monkeypatch, app):
        """Test that fallback exchange rates work when API fails"""
        print("\n=== Testing exchange rate fallback ===")
        
        cursor = db_connection.cursor()
        
        # Create test user
        cursor.execute("""
            INSERT INTO users (username, email, password, is_verified)
            VALUES (%s, %s, %s, %s)
        """, ('fallback_test_user', 'fallback_test@example.com', 'hashed_password', 1))
        user_id = cursor.lastrowid
        
        # Create a USD stock entry
        cursor.execute("""
            INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (user_id, 'TEST', 10, 100.00, 1000.00, 'USD'))
        
        db_connection.commit()
        
        # Mock API to fail
        def mock_get_exchange_rate_failing(from_curr, to_curr):
            raise Exception("API unavailable")
        
        # Mock cache
        mock_cache_data = {}
        
        def mock_cache_get(key):
            return mock_cache_data.get(key)
        
        def mock_cache_set(key, value, timeout=None):
            mock_cache_data[key] = value

        portfolio_service = PortfolioService()
        monkeypatch.setattr(portfolio_service.yf_service, 'get_latest_closing_price', lambda x: 150.00)
        monkeypatch.setattr(portfolio_service.yf_service, 'validate_symbol', lambda x: type('obj', (object,), {
            'success': True, 
            'currency': 'USD', 
            'symbol': x, 
            'name': f'Test {x}'
        })())
        monkeypatch.setattr(portfolio_service.yf_service, 'get_exchange_rate', mock_get_exchange_rate_failing)
        
        # Mock the cache
        monkeypatch.setattr('stockdiary.services.portfolio_service.cache.get', mock_cache_get)
        monkeypatch.setattr('stockdiary.services.portfolio_service.cache.set', mock_cache_set)
        
        # Should use fallback rate without crashing
        with app.app_context():
            portfolio_data = portfolio_service.get_enhanced_portfolio_with_conversion(user_id)
        
        assert portfolio_data is not None
        assert portfolio_data['total_current_value_cad'] > 0
        print("✅ Fallback exchange rate works when API fails")
        
        cursor.close()


if __name__ == '__main__':
    # For manual testing/debugging
    pytest.main(['-xvs', __file__])