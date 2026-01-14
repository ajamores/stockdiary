# test_yfinanceapi.py
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from stockdiary.services.yfinanceapi import YahooFinanceAPI, StockValidationResult
from stockdiary.services.portfolio_service import PortfolioService


class TestYahooFinanceAPI:
    """Test cases for YahooFinanceAPI service."""
    
    def test_initialization(self):
        """Test that YahooFinanceAPI initializes correctly."""
        api = YahooFinanceAPI()
        assert api.rate_limit_delay == 0.5
    
    def test_rate_limit(self):
        """Test rate limiting mechanism."""
        api = YahooFinanceAPI()
        
        # Mock time.sleep to test it's called
        with patch('time.sleep') as mock_sleep:
            api._rate_limit()
            mock_sleep.assert_called_once_with(0.5)
    
    def test_validate_symbol_empty(self):
        """Test validation with empty symbol."""
        api = YahooFinanceAPI()
        result = api.validate_symbol('')
        
        assert result.success == False
        assert 'Stock symbol is required' in result.error_message
    
    def test_validate_symbol_cached(self):
        """Test validation with cached result."""
        api = YahooFinanceAPI()
        
        # Create a mock cached result
        cached_result = StockValidationResult(
            success=True,
            symbol='AAPL',
            currency='USD',
            name='Apple Inc.'
        )
        
        # Mock cache to return cached result
        with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
            with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                mock_cache_get.return_value = cached_result
                
                result = api.validate_symbol('AAPL')
                
                # Should return cached result without calling API
                assert result == cached_result
                mock_cache_get.assert_called_once_with('yf_validate_AAPL')
                mock_cache_set.assert_not_called()  # Should not set cache
    
    def test_validate_symbol_success(self):
        """Test successful symbol validation."""
        api = YahooFinanceAPI()
        
        # Mock yf.Ticker and its info
        mock_info = {
            'symbol': 'AAPL',
            'currency': 'USD',
            'longName': 'Apple Inc.',
            'shortName': 'Apple'
        }
        
        mock_ticker = Mock()
        mock_ticker.info = mock_info
        
        with patch('yfinance.Ticker', return_value=mock_ticker):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        mock_cache_get.return_value = None  # Cache miss
                        
                        result = api.validate_symbol('AAPL')
                        
                        assert result.success == True
                        assert result.symbol == 'AAPL'
                        assert result.currency == 'USD'
                        assert result.name == 'Apple Inc.'
                        assert result.error_message is None
                        
                        # Should set cache
                        mock_cache_set.assert_called_once()
    
    def test_validate_symbol_no_currency(self):
        """Test validation when symbol has no currency info."""
        from unittest.mock import PropertyMock
        
        api = YahooFinanceAPI()
        
        # Create mock info as a regular dict
        mock_info = {'symbol': 'INVALID'}  # No currency key
        
        mock_ticker = Mock()
        # Use PropertyMock for .info attribute
        type(mock_ticker).info = PropertyMock(return_value=mock_info)
        
        with patch('yfinance.Ticker', return_value=mock_ticker):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        mock_cache_get.return_value = None
                        
                        result = api.validate_symbol('INVALID')
                        
                        # The method should return a StockValidationResult
                        assert isinstance(result, StockValidationResult), \
                            f"Expected StockValidationResult, got {type(result)}"
                        
                        # Check it's the error result we expect
                        assert result.success == False, \
                            f"Expected success=False, got success={result.success}"
                        
                        assert result.error_message is not None, \
                            "Error message should not be None"
                        
                        assert 'Invalid stock symbol' in result.error_message, \
                            f"Error message should contain 'Invalid stock symbol', got: {result.error_message}"
    
    def test_validate_symbol_api_exception(self):
        """Test validation when API throws exception."""
        api = YahooFinanceAPI()
        
        # Patch exactly what the module imports
        with patch('stockdiary.services.yfinanceapi.yf.Ticker') as MockTicker:
            MockTicker.side_effect = Exception("API Error")
            
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    # Ensure cache returns None
                    mock_cache_get.return_value = None
                    
                    # Also mock cache.set since validate_symbol might try to cache
                    with patch('stockdiary.services.yfinanceapi.cache.set'):
                        result = api.validate_symbol('ERROR')
                        
                        # CRITICAL: Check that cache.get was called with the right key
                        print(f"\nDEBUG: Was cache.get called? {mock_cache_get.called}")
                        print(f"DEBUG: cache.get call args: {mock_cache_get.call_args}")
                        
                        # Now check result
                        print(f"DEBUG: Result: {result}")
                        print(f"DEBUG: Result type: {type(result)}")
                        
                        # The key assertion: result should be StockValidationResult
                        if not isinstance(result, StockValidationResult):
                            print(f"ERROR: Result is not StockValidationResult!")
                            print(f"Result is: {result}")
                            print(f"Result type: {type(result)}")
                            # Try to see what it actually is
                            if hasattr(result, '__class__'):
                                print(f"Result class: {result.__class__}")
                            if isinstance(result, Mock):
                                print(f"It's a Mock! Mock name: {result._mock_name}")
                        
                        assert isinstance(result, StockValidationResult), \
                            f"Expected StockValidationResult instance, got {type(result)}"
                        
                        # Now we can safely access attributes
                        assert result.success == False
                        assert 'Error validating stock symbol' in result.error_message
    
    def test_get_latest_closing_price_cached(self):
        """Test getting price from cache."""
        api = YahooFinanceAPI()
        
        with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
            with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                mock_cache_get.return_value = 150.25  # Cached price
                
                price = api.get_latest_closing_price('AAPL')
                
                assert price == 150.25
                mock_cache_get.assert_called_once_with('yf_price_AAPL')
                mock_cache_set.assert_not_called()  # Should not update cache
    
    def test_get_latest_closing_price_success(self):
        """Test successful price fetch."""
        api = YahooFinanceAPI()
        
        # Create mock DataFrame for history
        mock_data = pd.DataFrame({
            'Close': [149.50, 150.25]
        }, index=[datetime.now() - timedelta(days=1), datetime.now()])
        
        mock_ticker = Mock()
        mock_ticker.history.return_value = mock_data
        
        with patch('yfinance.Ticker', return_value=mock_ticker):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        mock_cache_get.return_value = None  # Cache miss
                        
                        price = api.get_latest_closing_price('AAPL')
                        
                        assert price == 150.25
                        mock_cache_set.assert_called_once_with('yf_price_AAPL', 150.25, timeout=1800)
    
    def test_get_latest_closing_price_empty_data(self):
        """Test price fetch when data is empty."""
        api = YahooFinanceAPI()
        
        # Create truly empty DataFrame
        empty_df = pd.DataFrame()
        
        mock_ticker = Mock()
        mock_ticker.history.return_value = empty_df
        
        with patch('stockdiary.services.yfinanceapi.yf.Ticker', return_value=mock_ticker):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        # IMPORTANT: Make sure cache.get returns None, not a Mock
                        mock_cache_get.return_value = None
                        
                        # Call the method
                        price = api.get_latest_closing_price('AAPL')
                        
                        # Should return None when DataFrame is empty
                        assert price is None, f"Expected None for empty data, got {price}"
                        
                        # Verify cache.get was called
                        assert mock_cache_get.called
    def test_get_latest_closing_price_api_error(self):
        """Test price fetch when API errors."""
        api = YahooFinanceAPI()
        
        with patch('stockdiary.services.yfinanceapi.yf.Ticker', side_effect=Exception("API Error")):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        mock_cache_get.return_value = None
                        
                        price = api.get_latest_closing_price('AAPL')
                        
                        # Should return None on exception
                        assert price is None, f"Expected None on API error, got {price}"
                        
    def test_get_batch_historical_data_cached(self):
        """Test batch historical data from cache."""
        api = YahooFinanceAPI()
        
        cached_data = {
            'AAPL': [{'date': '2024-01-01', 'close': 150.0}],
            'MSFT': [{'date': '2024-01-01', 'close': 300.0}]
        }
        
        with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
            with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                mock_cache_get.return_value = cached_data
                
                result = api.get_batch_historical_data(['AAPL', 'MSFT'], days=90)
                
                assert result == cached_data
                mock_cache_set.assert_not_called()  # Should not update cache
    
    def test_get_batch_historical_data_success(self):
        """Test successful batch historical data fetch."""
        api = YahooFinanceAPI()
        
        # Create mock data
        dates = pd.date_range(start='2024-01-01', periods=5, freq='D')
        mock_data = pd.DataFrame({
            'Close': [150.0, 151.0, 152.0, 153.0, 154.0],
            'Open': [149.0, 150.0, 151.0, 152.0, 153.0],
            'High': [151.0, 152.0, 153.0, 154.0, 155.0],
            'Low': [148.0, 149.0, 150.0, 151.0, 152.0],
            'Volume': [1000000, 1100000, 1200000, 1300000, 1400000]
        }, index=dates)
        
        # Mock yf.Tickers
        mock_ticker_a = Mock()
        mock_ticker_a.history.return_value = mock_data
        
        mock_ticker_m = Mock()
        mock_ticker_m.history.return_value = mock_data
        
        mock_tickers = Mock()
        mock_tickers.tickers = {
            'AAPL': mock_ticker_a,
            'MSFT': mock_ticker_m
        }
        
        with patch('yfinance.Tickers', return_value=mock_tickers):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        mock_cache_get.return_value = None  # Cache miss
                        
                        result = api.get_batch_historical_data(['AAPL', 'MSFT'], days=90)
                        
                        assert 'AAPL' in result
                        assert 'MSFT' in result
                        assert len(result['AAPL']) == 5
                        assert len(result['MSFT']) == 5
                        
                        # Check data structure
                        for stock_data in result.values():
                            for day_data in stock_data:
                                assert 'date' in day_data
                                assert 'close' in day_data
                                assert 'open' in day_data
                                assert 'high' in day_data
                                assert 'low' in day_data
                                assert 'volume' in day_data
                        
                        # Should set cache
                        mock_cache_set.assert_called_once()
    
    def test_get_batch_historical_data_empty(self):
        """Test batch historical data with empty results."""
        api = YahooFinanceAPI()
        
        # Create empty DataFrame
        empty_df = pd.DataFrame()
        
        mock_ticker = Mock()
        mock_ticker.history.return_value = empty_df
        
        mock_tickers = Mock()
        mock_tickers.tickers = {'AAPL': mock_ticker}
        
        with patch('stockdiary.services.yfinanceapi.yf.Tickers', return_value=mock_tickers):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        mock_cache_get.return_value = None
                        
                        result = api.get_batch_historical_data(['AAPL'], days=90)
                        
                        # Should return dictionary with empty list for AAPL
                        assert isinstance(result, dict), f"Expected dict, got {type(result)}"
                        assert 'AAPL' in result, f"AAPL not in result: {result.keys()}"
                        assert result['AAPL'] == [], f"Expected empty list, got {result['AAPL']}"
    

    def test_get_batch_historical_data_partial_failure(self):
        """Test batch historical data when some symbols fail."""
        api = YahooFinanceAPI()
        
        # Create mock data for successful symbol
        dates = [datetime.now()]
        mock_data = pd.DataFrame({
            'Close': [150.0],
            'Open': [149.0],
            'High': [151.0],
            'Low': [148.0],
            'Volume': [1000000]
        }, index=dates)
        
        # Create mocks
        mock_ticker_success = Mock()
        mock_ticker_success.history.return_value = mock_data
        
        mock_ticker_fail = Mock()
        mock_ticker_fail.history.side_effect = Exception("API Error")
        
        mock_tickers = Mock()
        mock_tickers.tickers = {
            'AAPL': mock_ticker_success,
            'FAIL': mock_ticker_fail
        }
        
        with patch('stockdiary.services.yfinanceapi.yf.Tickers', return_value=mock_tickers):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        mock_cache_get.return_value = None
                        
                        result = api.get_batch_historical_data(['AAPL', 'FAIL'], days=90)
                        
                        # Check structure
                        assert isinstance(result, dict)
                        assert 'AAPL' in result
                        assert 'FAIL' in result
                        
                        # Check results
                        # AAPL should have data
                        assert len(result['AAPL']) > 0, "AAPL should have historical data"
                        
                        # FAIL should be empty list
                        assert result['FAIL'] == [], f"FAIL symbol should return empty list, got {result['FAIL']}"
    
    def test_get_batch_historical_data_api_error(self):
        """Test batch historical data when API fails."""
        api = YahooFinanceAPI()
        
        with patch('stockdiary.services.yfinanceapi.yf.Tickers', side_effect=Exception("API Error")):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        # CRITICAL: cache.get must return None for cache miss
                        mock_cache_get.return_value = None
                        
                        result = api.get_batch_historical_data(['AAPL', 'MSFT'], days=90)
                        
                        # Debug
                        print(f"\nDEBUG test_get_batch_historical_data_api_error:")
                        print(f"Result type: {type(result)}")
                        print(f"Result: {result}")
                        
                        # Should return dict with empty lists
                        assert isinstance(result, dict)
                        assert 'AAPL' in result
                        assert 'MSFT' in result
                        assert result['AAPL'] == []
                        assert result['MSFT'] == []
    
    def test_get_exchange_rate_same_currency(self):
        """Test exchange rate for same currency."""
        api = YahooFinanceAPI()
        
        rate = api.get_exchange_rate('USD', 'USD')
        assert rate == 1.0
        
        rate = api.get_exchange_rate('CAD', 'CAD')
        assert rate == 1.0
    
    def test_get_exchange_rate_unsupported_pair(self):
        """Test unsupported currency pair."""
        api = YahooFinanceAPI()
        
        rate = api.get_exchange_rate('EUR', 'USD')
        assert rate == 1.0  # Default
    
    def test_get_exchange_rate_cached(self):
        """Test exchange rate from cache."""
        api = YahooFinanceAPI()
        
        with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
            with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                mock_cache_get.return_value = 1.35  # Cached rate
                
                rate = api.get_exchange_rate('USD', 'CAD')
                
                assert rate == 1.35
                mock_cache_get.assert_called_once_with('yf_fx_USD_CAD')
                mock_cache_set.assert_not_called()
    
    def test_get_exchange_rate_usd_to_cad_success(self):
        """Test USD to CAD exchange rate fetch."""
        api = YahooFinanceAPI()
        
        # Mock yfinance data
        mock_data = pd.DataFrame({
            'Close': [1.35]
        }, index=[datetime.now()])
        
        mock_ticker = Mock()
        mock_ticker.history.return_value = mock_data
        
        with patch('yfinance.Ticker', return_value=mock_ticker):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        mock_cache_get.return_value = None  # Cache miss
                        
                        rate = api.get_exchange_rate('USD', 'CAD')
                        
                        # Should get rate from API
                        assert rate == 1.35
                        mock_cache_set.assert_called_once_with('yf_fx_USD_CAD', 1.35, timeout=86400)
    
    def test_get_exchange_rate_cad_to_usd_success(self):
        """Test CAD to USD exchange rate fetch (inverted)."""
        api = YahooFinanceAPI()
        
        # Mock yfinance data - 1 USD = 1.35 CAD
        mock_data = pd.DataFrame({
            'Close': [1.35]
        }, index=[datetime.now()])
        
        mock_ticker = Mock()
        mock_ticker.history.return_value = mock_data
        
        with patch('yfinance.Ticker', return_value=mock_ticker):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        mock_cache_get.return_value = None
                        
                        rate = api.get_exchange_rate('CAD', 'USD')
                        
                        # Should invert the rate: 1/1.35 ≈ 0.7407
                        expected_rate = round(1 / 1.35, 4)
                        assert rate == expected_rate
                        mock_cache_set.assert_called_once_with('yf_fx_CAD_USD', expected_rate, timeout=86400)
    
    def test_get_exchange_rate_api_error_usd_cad(self):
        """Test USD to CAD when API fails (fallback)."""
        api = YahooFinanceAPI()
        
        with patch('stockdiary.services.yfinanceapi.yf.Ticker', side_effect=Exception("API Error")):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        # Cache miss
                        mock_cache_get.return_value = None
                        
                        rate = api.get_exchange_rate('USD', 'CAD')
                        
                        # Should use fallback rate 1.35
                        assert rate == 1.35, f"Expected fallback 1.35, got {rate}"
    
    def test_get_exchange_rate_api_error_cad_usd(self):
        """Test CAD to USD when API fails (fallback)."""
        api = YahooFinanceAPI()
        
        with patch('stockdiary.services.yfinanceapi.yf.Ticker', side_effect=Exception("API Error")):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        # Cache miss
                        mock_cache_get.return_value = None
                        
                        rate = api.get_exchange_rate('CAD', 'USD')
                        
                        # Should use fallback rate 0.74
                        assert rate == 0.74, f"Expected fallback 0.74, got {rate}"


class TestYahooFinanceAPIEdgeCases:
    """Edge case tests for YahooFinanceAPI."""
    
    def test_symbol_case_insensitive(self):
        """Test that symbols are converted to uppercase."""
        api = YahooFinanceAPI()
        
        with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
            # Test lowercase
            api.validate_symbol('aapl')
            mock_cache_get.assert_called_with('yf_validate_AAPL')
            
            # Test mixed case
            mock_cache_get.reset_mock()
            api.validate_symbol('MsFt')
            mock_cache_get.assert_called_with('yf_validate_MSFT')
    
    def test_symbol_whitespace(self):
        """Test that symbols are stripped of whitespace."""
        api = YahooFinanceAPI()
        
        with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
            api.validate_symbol('  AAPL  ')
            mock_cache_get.assert_called_with('yf_validate_AAPL')
    
    def test_price_rounding(self):
        """Test price rounding to 2 decimal places."""
        api = YahooFinanceAPI()
        
        # Create mock data with price that needs rounding
        mock_data = pd.DataFrame({
            'Close': [150.123456]
        }, index=[datetime.now()])
        
        mock_ticker = Mock()
        mock_ticker.history.return_value = mock_data
        
        with patch('stockdiary.services.yfinanceapi.yf.Ticker', return_value=mock_ticker):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        # Cache miss
                        mock_cache_get.return_value = None
                        
                        price = api.get_latest_closing_price('AAPL')
                        
                        # Should round to 2 decimal places
                        assert price == 150.12, f"Expected 150.12, got {price}"
                        
                        # Should cache the rounded price
                        mock_cache_set.assert_called_with('yf_price_AAPL', 150.12, timeout=1800)
    
    def test_historical_data_date_formatting(self):
        """Test historical data date formatting."""
        api = YahooFinanceAPI()
        
        # Create mock data with datetime index
        dates = [datetime(2024, 1, 1), datetime(2024, 1, 2)]
        mock_data = pd.DataFrame({
            'Close': [150.0, 151.0],
            'Open': [149.0, 150.0],
            'High': [151.0, 152.0],
            'Low': [148.0, 149.0],
            'Volume': [1000000, 1100000]
        }, index=dates)
        
        mock_ticker = Mock()
        mock_ticker.history.return_value = mock_data
        
        mock_tickers = Mock()
        mock_tickers.tickers = {'AAPL': mock_ticker}
        
        with patch('yfinance.Tickers', return_value=mock_tickers):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get'):
                    result = api.get_batch_historical_data(['AAPL'], days=90)
                    
                    # Check date formatting
                    for day_data in result['AAPL']:
                        assert day_data['date'] in ['2024-01-01', '2024-01-02']
    
    def test_volume_conversion_to_int(self):
        """Test that volume is converted to int."""
        api = YahooFinanceAPI()
        
        mock_data = pd.DataFrame({
            'Close': [150.0],
            'Open': [149.0],
            'High': [151.0],
            'Low': [148.0],
            'Volume': [1000000.5]  # Float volume
        }, index=[datetime.now()])
        
        mock_ticker = Mock()
        mock_ticker.history.return_value = mock_data
        
        mock_tickers = Mock()
        mock_tickers.tickers = {'AAPL': mock_ticker}
        
        with patch('stockdiary.services.yfinanceapi.yf.Tickers', return_value=mock_tickers):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        mock_cache_get.return_value = None
                        
                        result = api.get_batch_historical_data(['AAPL'], days=90)
                        
                        # Volume should be converted to int
                        assert result['AAPL'][0]['volume'] == 1000000, \
                            f"Expected volume 1000000 (int), got {result['AAPL'][0]['volume']}"
    
    def test_exchange_rate_rounding(self):
        """Test exchange rate rounding to 4 decimal places."""
        api = YahooFinanceAPI()
        
        # Mock data with rate that needs rounding
        mock_data = pd.DataFrame({
            'Close': [1.350123]
        }, index=[datetime.now()])
        
        mock_ticker = Mock()
        mock_ticker.history.return_value = mock_data
        
        with patch('stockdiary.services.yfinanceapi.yf.Ticker', return_value=mock_ticker):
            with patch.object(api, '_rate_limit'):
                with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
                    with patch('stockdiary.services.yfinanceapi.cache.set') as mock_cache_set:
                        # Cache miss
                        mock_cache_get.return_value = None
                        
                        rate = api.get_exchange_rate('USD', 'CAD')
                        
                        # Should round to 4 decimal places
                        assert rate == 1.3501, f"Expected 1.3501, got {rate}"
                        
                        # Should cache the rounded rate
                        mock_cache_set.assert_called_with('yf_fx_USD_CAD', 1.3501, timeout=86400)
    
    def test_cache_key_generation(self):
        """Test cache key generation for different methods."""
        api = YahooFinanceAPI()
        
        # Test validation cache key
        with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
            api.validate_symbol('AAPL')
            mock_cache_get.assert_called_with('yf_validate_AAPL')
        
        # Test price cache key
        with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
            api.get_latest_closing_price('MSFT')
            mock_cache_get.assert_called_with('yf_price_MSFT')
        
        # Test batch historical cache key (sorted symbols)
        with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
            api.get_batch_historical_data(['MSFT', 'AAPL'], days=90)
            mock_cache_get.assert_called_with('yf_batch_hist_AAPL_MSFT_90')
        
        # Test exchange rate cache key
        with patch('stockdiary.services.yfinanceapi.cache.get') as mock_cache_get:
            api.get_exchange_rate('USD', 'CAD')
            mock_cache_get.assert_called_with('yf_fx_USD_CAD')


class TestStockValidationResult:
    """Tests for StockValidationResult dataclass."""
    
    def test_dataclass_creation(self):
        """Test creating StockValidationResult instances."""
        # Success case
        success_result = StockValidationResult(
            success=True,
            symbol='AAPL',
            currency='USD',
            name='Apple Inc.',
            error_message=None
        )
        
        assert success_result.success == True
        assert success_result.symbol == 'AAPL'
        assert success_result.currency == 'USD'
        assert success_result.name == 'Apple Inc.'
        assert success_result.error_message is None
        
        # Error case
        error_result = StockValidationResult(
            success=False,
            symbol=None,
            currency=None,
            name=None,
            error_message='Invalid symbol'
        )
        
        assert error_result.success == False
        assert error_result.symbol is None
        assert error_result.currency is None
        assert error_result.name is None
        assert error_result.error_message == 'Invalid symbol'
    
    def test_dataclass_defaults(self):
        """Test dataclass default values."""
        result = StockValidationResult(success=False)
        
        assert result.success == False
        assert result.symbol is None
        assert result.currency is None
        assert result.name is None
        assert result.error_message is None

    def test_xss_symbol_validation_fixed(self):
        """Test the fixed validation."""
        service = YahooFinanceAPI()
        
        test_cases = [
            # (input, should_succeed, description)
            ("<script>alert('xss')</script>", False, "HTML tags"),
            ("<SCRIPT>TEST</SCRIPT>", False, "Upper case script"),
            ("<div>test</div>", False, "HTML div"),
            ("AAPL", True, "Valid symbol"),
            ("TSLA", True, "Another valid"),
            ("", False, "Empty"),
            ("A" * 11, False, "Too long"),
            ("123", False, "Numbers"),
            ("AAPL123", False, "Mixed alphanumeric"),
        ]
        
        for symbol, should_succeed, description in test_cases:
            result = service.validate_symbol(symbol)
            success = result.success
            
            if should_succeed:
                assert success, f"'{symbol}' should succeed ({description})"
                print(f"✅ '{symbol}' correctly accepted")
            else:
                assert not success, f"'{symbol}' should fail ({description})"
                print(f"✅ '{symbol}' correctly rejected: {result.error_message}")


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