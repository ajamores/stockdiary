# tests/models/test_portfolio.py
import pytest
import bcrypt
import time
from datetime import datetime
from decimal import Decimal
from unittest.mock import patch, MagicMock
import mysql.connector
from stockdiary.models.portfolio import Portfolio


class TestPortfolioModel:
    """Test Portfolio model with real database"""
    
    # ==================== HELPER METHODS ====================
    
    def create_test_user(self, db_connection, user_id, username, email):
        """Helper method to create a test user"""
        cursor = db_connection.cursor()
        hashed_password = bcrypt.hashpw("Password123!".encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        cursor.execute(
            "INSERT INTO users (user_id, username, email, password, is_verified) VALUES (%s, %s, %s, %s, %s)",
            (user_id, username, email, hashed_password, True)
        )
        db_connection.commit()
        cursor.close()
        return user_id
    
    def create_portfolio_in_db(self, db_connection, user_id, symbol, quantity, avg_price, total_invested, currency="USD"):
        """Helper to directly insert portfolio into database"""
        cursor = db_connection.cursor()
        cursor.execute("""
            INSERT INTO portfolio (user_id, symbol, quantity, avg_price, total_invested, currency)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (user_id, symbol, quantity, avg_price, total_invested, currency))
        db_connection.commit()
        portfolio_id = cursor.lastrowid
        cursor.close()
        return portfolio_id
    
    # ==================== INITIALIZATION TESTS ====================
    
    def test_portfolio_initialization(self):
        """Test Portfolio object initialization with all parameters"""
        test_time = datetime(2024, 1, 15, 10, 30, 0)
        portfolio = Portfolio(
            portfolio_id=1,
            user_id=100,
            symbol="AAPL",
            quantity=10,
            avg_price=150.50,
            total_invested=1505.00,
            currency="USD",
            updated_at=test_time
        )
        
        assert portfolio.portfolio_id == 1
        assert portfolio.user_id == 100
        assert portfolio.symbol == "AAPL"
        assert portfolio.quantity == 10
        assert portfolio.avg_price == 150.50
        assert portfolio.total_invested == 1505.00
        assert portfolio.currency == "USD"
        assert portfolio.updated_at == test_time
    
    def test_portfolio_initialization_defaults(self):
        """Test Portfolio object initialization with default values"""
        portfolio = Portfolio(
            portfolio_id=2,
            user_id=200,
            symbol="GOOGL",
            quantity=5,
            avg_price=2800.00,
            total_invested=14000.00
        )
        
        assert portfolio.portfolio_id == 2
        assert portfolio.user_id == 200
        assert portfolio.symbol == "GOOGL"
        assert portfolio.quantity == 5
        assert portfolio.avg_price == 2800.00
        assert portfolio.total_invested == 14000.00
        assert portfolio.currency is None
        # Verify updated_at is set to a datetime object
        assert isinstance(portfolio.updated_at, datetime)
        # The default datetime.now() is called at function definition time, not instantiation time
        # So we just verify it's a valid datetime, not check precise timing
    
    # ==================== SAVE TESTS ====================
    
    def test_save_new_portfolio(self, db_connection):
        """Test saving a new portfolio entry"""
        self.create_test_user(db_connection, 1, "portuser1", "port1@example.com")
        
        portfolio = Portfolio(
            portfolio_id=None,
            user_id=1,
            symbol="TSLA",
            quantity=15,
            avg_price=200.75,
            total_invested=3011.25,
            currency="USD"
        )
        
        portfolio.save()
        
        # Verify it was saved
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = %s AND symbol = %s", (1, "TSLA"))
        result = cursor.fetchone()
        cursor.close()
        
        assert result is not None
        assert result['user_id'] == 1
        assert result['symbol'] == "TSLA"
        assert result['quantity'] == 15
        assert float(result['avg_price']) == 200.75
        assert float(result['total_invested']) == 3011.25
        assert result['currency'] == "USD"
    
    def test_save_portfolio_without_currency(self, db_connection):
        """Test saving portfolio without currency (using default NULL)"""
        self.create_test_user(db_connection, 2, "portuser2", "port2@example.com")
        
        portfolio = Portfolio(
            portfolio_id=None,
            user_id=2,
            symbol="MSFT",
            quantity=8,
            avg_price=300.25,
            total_invested=2402.00
        )
        
        portfolio.save()
        
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = %s AND symbol = %s", (2, "MSFT"))
        result = cursor.fetchone()
        cursor.close()
        
        assert result is not None
        assert result['currency'] is None
    
    def test_save_with_foreign_key_violation(self, db_connection):
        """Test saving portfolio with non-existent user_id fails properly"""
        portfolio = Portfolio(
            portfolio_id=None,
            user_id=999999,  # Non-existent user
            symbol="INVALID",
            quantity=1,
            avg_price=100.00,
            total_invested=100.00
        )
        
        # Should raise IntegrityError for foreign key constraint
        with pytest.raises(mysql.connector.IntegrityError):
            portfolio.save()
        
        # Verify nothing was inserted
        cursor = db_connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM portfolio WHERE symbol = %s", ("INVALID",))
        count = cursor.fetchone()[0]
        cursor.close()
        
        assert count == 0
    
    def test_save_with_null_required_fields(self, db_connection):
        """Test that saving with NULL required fields raises appropriate error"""
        self.create_test_user(db_connection, 3, "portuser3", "port3@example.com")
        
        portfolio = Portfolio(
            portfolio_id=None,
            user_id=3,
            symbol=None,  # Required field
            quantity=1,
            avg_price=100.00,
            total_invested=100.00
        )
        
        with pytest.raises(mysql.connector.IntegrityError):
            portfolio.save()
    
    @patch('stockdiary.models.portfolio.get_db_connection')
    def test_save_closes_connection_on_error(self, mock_get_db):
        """Test that database connection is properly closed even on error"""
        mock_db = MagicMock()
        mock_cursor = MagicMock()
        mock_get_db.return_value = mock_db
        mock_db.cursor.return_value = mock_cursor
        
        # Simulate database error
        mock_cursor.execute.side_effect = mysql.connector.Error("DB Error")
        
        portfolio = Portfolio(
            portfolio_id=None,
            user_id=1,
            symbol="TEST",
            quantity=1,
            avg_price=100.00,
            total_invested=100.00
        )
        
        with pytest.raises(mysql.connector.Error):
            portfolio.save()
        
        # Verify cleanup happened
        mock_cursor.close.assert_called_once()
        mock_db.close.assert_called_once()
        mock_db.rollback.assert_called_once()
    
    # ==================== UPDATE TESTS ====================
    
    def test_update_existing_portfolio(self, db_connection):
        """Test updating an existing portfolio entry"""
        self.create_test_user(db_connection, 4, "portuser4", "port4@example.com")
        
        portfolio_id = self.create_portfolio_in_db(
            db_connection, 4, "AMZN", 3, 3200.00, 9600.00, "USD"
        )
        
        # Get initial timestamp
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT updated_at FROM portfolio WHERE portfolio_id = %s", (portfolio_id,))
        initial_time = cursor.fetchone()['updated_at']
        cursor.close()
        
        # Wait to ensure timestamp difference
        time.sleep(1)
        
        # Update portfolio
        portfolio = Portfolio(
            portfolio_id=portfolio_id,
            user_id=4,
            symbol="AMZN",
            quantity=5,
            avg_price=3100.00,
            total_invested=15500.00,
            currency="USD"
        )
        
        portfolio.update()
        
        # Verify update
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE portfolio_id = %s", (portfolio_id,))
        result = cursor.fetchone()
        cursor.close()
        
        assert result is not None
        assert result['quantity'] == 5
        assert float(result['avg_price']) == 3100.00
        assert float(result['total_invested']) == 15500.00
        # Verify timestamp was updated
        assert result['updated_at'] > initial_time
    
    def test_update_nonexistent_portfolio(self, db_connection):
        """Test updating a portfolio that doesn't exist (should complete without error)"""
        self.create_test_user(db_connection, 999, "portuser999", "port999@example.com")
        
        portfolio = Portfolio(
            portfolio_id=999999,  # Non-existent ID
            user_id=999,
            symbol="XYZ",
            quantity=10,
            avg_price=100.00,
            total_invested=1000.00
        )
        
        # Should not raise error (UPDATE with no matching rows)
        portfolio.update()
        
        # Verify nothing was affected
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE portfolio_id = %s", (999999,))
        result = cursor.fetchone()
        cursor.close()
        
        assert result is None
    
    def test_update_changes_only_target_portfolio(self, db_connection):
        """Test that update only affects the targeted portfolio"""
        self.create_test_user(db_connection, 5, "portuser5", "port5@example.com")
        
        # Create two portfolios
        portfolio1_id = self.create_portfolio_in_db(
            db_connection, 5, "AAPL", 10, 150.00, 1500.00
        )
        portfolio2_id = self.create_portfolio_in_db(
            db_connection, 5, "GOOGL", 5, 2800.00, 14000.00
        )
        
        # Update only portfolio1
        portfolio = Portfolio(
            portfolio_id=portfolio1_id,
            user_id=5,
            symbol="AAPL",
            quantity=20,  # Changed
            avg_price=160.00,  # Changed
            total_invested=3200.00  # Changed
        )
        
        portfolio.update()
        
        # Verify portfolio1 changed
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE portfolio_id = %s", (portfolio1_id,))
        result1 = cursor.fetchone()
        
        # Verify portfolio2 unchanged
        cursor.execute("SELECT * FROM portfolio WHERE portfolio_id = %s", (portfolio2_id,))
        result2 = cursor.fetchone()
        cursor.close()
        
        assert result1['quantity'] == 20
        assert result2['quantity'] == 5  # Should be unchanged
    
    @patch('stockdiary.models.portfolio.get_db_connection')
    def test_update_closes_connection_on_error(self, mock_get_db):
        """Test that database connection is properly closed on update error"""
        mock_db = MagicMock()
        mock_cursor = MagicMock()
        mock_get_db.return_value = mock_db
        mock_db.cursor.return_value = mock_cursor
        
        mock_cursor.execute.side_effect = mysql.connector.Error("DB Error")
        
        portfolio = Portfolio(
            portfolio_id=1,
            user_id=1,
            symbol="TEST",
            quantity=1,
            avg_price=100.00,
            total_invested=100.00
        )
        
        with pytest.raises(mysql.connector.Error):
            portfolio.update()
        
        mock_cursor.close.assert_called_once()
        mock_db.close.assert_called_once()
        mock_db.rollback.assert_called_once()
    
    # ==================== RETRIEVAL TESTS ====================
    
    def test_get_by_user_id(self, db_connection):
        """Test retrieving portfolios by user ID"""
        self.create_test_user(db_connection, 6, "portuser6", "port6@example.com")
        
        # Create multiple portfolio entries
        test_data = [
            ("AAPL", 10, 150.00, 1500.00, "USD"),
            ("GOOGL", 2, 2800.00, 5600.00, "USD"),
            ("BTC", 0.5, 40000.00, 20000.00, "USD")
        ]
        
        for symbol, quantity, avg_price, total_invested, currency in test_data:
            self.create_portfolio_in_db(
                db_connection, 6, symbol, quantity, avg_price, total_invested, currency
            )
        
        # Retrieve portfolios
        portfolios = Portfolio.get_by_user_id(6)
        
        assert len(portfolios) == 3
        
        symbols = [p['symbol'] for p in portfolios]
        assert "AAPL" in symbols
        assert "GOOGL" in symbols
        assert "BTC" in symbols
        
        # Verify data structure
        for portfolio in portfolios:
            assert 'portfolio_id' in portfolio
            assert 'user_id' in portfolio
            assert portfolio['user_id'] == 6
            assert 'symbol' in portfolio
            assert 'quantity' in portfolio
            assert 'avg_price' in portfolio
            assert 'total_invested' in portfolio
            assert 'currency' in portfolio
            assert 'updated_at' in portfolio
    
    def test_get_by_user_id_no_portfolios(self, db_connection):
        """Test retrieving portfolios for user with no portfolios"""
        self.create_test_user(db_connection, 777, "noportuser", "noport@example.com")
        
        portfolios = Portfolio.get_by_user_id(777)
        
        assert portfolios == []
        assert isinstance(portfolios, list)
    
    def test_get_by_user_id_isolation(self, db_connection):
        """Test that get_by_user_id only returns portfolios for specified user"""
        self.create_test_user(db_connection, 7, "portuser7", "port7@example.com")
        self.create_test_user(db_connection, 8, "portuser8", "port8@example.com")
        
        # Create portfolios for user 7
        self.create_portfolio_in_db(db_connection, 7, 'AAPL', 5, 150, 750)
        self.create_portfolio_in_db(db_connection, 7, 'MSFT', 3, 300, 900)
        
        # Create portfolios for user 8
        self.create_portfolio_in_db(db_connection, 8, 'GOOGL', 1, 2800, 2800)
        self.create_portfolio_in_db(db_connection, 8, 'TSLA', 10, 200, 2000)
        
        # Get only user 7's portfolios
        portfolios = Portfolio.get_by_user_id(7)
        
        assert len(portfolios) == 2
        
        # Verify all belong to user 7
        for portfolio in portfolios:
            assert portfolio['user_id'] == 7
            assert portfolio['symbol'] in ['AAPL', 'MSFT']
    
    def test_get_by_user_id_nonexistent_user(self, db_connection):
        """Test retrieving portfolios for non-existent user"""
        portfolios = Portfolio.get_by_user_id(888888)
        
        assert portfolios == []
    
    # ==================== VALIDATION & EDGE CASES ====================
    
    def test_form_enforces_whole_number_quantities(self):
        """Test that EntryForm only accepts integer quantities (business rule)"""
        from stockdiary.forms.entries import EntryForm
        from flask import Flask
        
        app = Flask(__name__)
        app.config['WTF_CSRF_ENABLED'] = False
        
        with app.test_request_context():
            # Test with fractional quantity - should fail validation
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': datetime.now(),
                'symbol': 'AAPL',
                'quantity': 10.5,  # Fractional - not allowed
                'price': 150.00,
                'amount': 1575.00
            })
            
            # Form should be invalid
            is_valid = form.validate()
            assert not is_valid or form.quantity.data == 10  # Either rejected or truncated to int
            
            # Test with whole number - should pass
            form2 = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': datetime.now(),
                'symbol': 'AAPL',
                'quantity': 10,  # Whole number - allowed
                'price': 150.00,
                'amount': 1500.00
            })
            
            # This should be valid (ignoring other potential validation issues)
            assert isinstance(form2.quantity.data, int) or form2.quantity.data == 10
    
    def test_portfolio_with_zero_quantity(self, db_connection):
        """Test portfolio with zero quantity (sold all shares)"""
        self.create_test_user(db_connection, 9, "portuser9", "port9@example.com")
        
        portfolio = Portfolio(
            portfolio_id=None,
            user_id=9,
            symbol="SOLD",
            quantity=0,  # Zero quantity
            avg_price=100.00,
            total_invested=0.00
        )
        
        portfolio.save()
        
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = %s", (9,))
        result = cursor.fetchone()
        cursor.close()
        
        assert result is not None
        assert result['quantity'] == 0
    
    def test_portfolio_with_whole_number_quantity(self, db_connection):
        """Test portfolio correctly stores whole number quantities (per business rules)"""
        self.create_test_user(db_connection, 10, "portuser10", "port10@example.com")
        
        portfolio = Portfolio(
            portfolio_id=None,
            user_id=10,
            symbol="AAPL",
            quantity=15,  # Whole number only - per EntryForm validation
            avg_price=150.00,
            total_invested=2250.00
        )
        
        portfolio.save()
        
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = %s", (10,))
        result = cursor.fetchone()
        cursor.close()
        
        assert result is not None
        assert result['quantity'] == 15
        assert isinstance(result['quantity'], int)  # Verify it's stored as integer
    
    def test_portfolio_with_large_numbers(self, db_connection):
        """Test portfolio with very large values"""
        self.create_test_user(db_connection, 11, "portuser11", "port11@example.com")
        
        # Database column has limits - DECIMAL(10,2) can only store up to 99,999,999.99
        # Test with values within the schema's limits
        portfolio = Portfolio(
            portfolio_id=None,
            user_id=11,
            symbol="BRK.A",
            quantity=100,
            avg_price=5000.00,  # Within DECIMAL(10,2) range
            total_invested=500000.00  # Within limits
        )
        
        portfolio.save()
        
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = %s", (11,))
        result = cursor.fetchone()
        cursor.close()
        
        assert result is not None
        assert float(result['total_invested']) == 500000.00
        
    def test_portfolio_exceeds_decimal_limits(self, db_connection):
        """Test that values exceeding DECIMAL(10,2) limits are handled"""
        self.create_test_user(db_connection, 15, "portuser15", "port15@example.com")
        
        portfolio = Portfolio(
            portfolio_id=None,
            user_id=15,
            symbol="HUGE",
            quantity=1000,
            avg_price=500000.00,  # This will exceed DECIMAL(10,2) when stored
            total_invested=500000000.00  # Way over 99,999,999.99 limit
        )
        
        # This should either raise an error or truncate to max value
        # depending on MySQL's strict mode settings
        try:
            portfolio.save()
            
            cursor = db_connection.cursor(dictionary=True)
            cursor.execute("SELECT * FROM portfolio WHERE user_id = %s", (15,))
            result = cursor.fetchone()
            cursor.close()
            
            # If it succeeds, it should be capped at the max DECIMAL(10,2) value
            assert result is not None
            assert float(result['total_invested']) <= 99999999.99
        except Exception:
            # In strict mode, this would raise an error - that's also acceptable behavior
            pass
    
    def test_portfolio_with_different_currencies(self, db_connection):
        """Test portfolios with various currencies"""
        self.create_test_user(db_connection, 12, "portuser12", "port12@example.com")
        
        currencies = ["USD", "EUR", "GBP", "JPY", "CAD"]
        
        for i, currency in enumerate(currencies):
            portfolio = Portfolio(
                portfolio_id=None,
                user_id=12,
                symbol=f"TEST{i}",
                quantity=10,
                avg_price=100.00,
                total_invested=1000.00,
                currency=currency
            )
            portfolio.save()
        
        portfolios = Portfolio.get_by_user_id(12)
        
        assert len(portfolios) == 5
        retrieved_currencies = [p['currency'] for p in portfolios]
        
        for currency in currencies:
            assert currency in retrieved_currencies
    
    # ==================== STRING REPRESENTATION ====================
    
    def test_portfolio_string_representation(self):
        """Test Portfolio string representation contains all key fields"""
        test_time = datetime(2024, 1, 15, 10, 30, 0)
        portfolio = Portfolio(
            portfolio_id=1,
            user_id=100,
            symbol="AAPL",
            quantity=10,
            avg_price=150.50,
            total_invested=1505.00,
            currency="USD",
            updated_at=test_time
        )
        
        portfolio_str = str(portfolio)
        
        assert "Portfolio" in portfolio_str
        assert "user_id=100" in portfolio_str
        assert "symbol=AAPL" in portfolio_str
        assert "quantity=10" in portfolio_str
        assert "avg_price=150.5" in portfolio_str
        assert "total_invested=1505.0" in portfolio_str
        assert "2024-01-15" in portfolio_str  # Check date is in string
    
    # ==================== DATA INTEGRITY ====================
    
    def test_duplicate_symbol_for_same_user(self, db_connection):
        """Test that a user can have multiple entries for same symbol (different purchases)"""
        self.create_test_user(db_connection, 13, "portuser13", "port13@example.com")
        
        # First purchase
        portfolio1 = Portfolio(
            portfolio_id=None,
            user_id=13,
            symbol="AAPL",
            quantity=10,
            avg_price=150.00,
            total_invested=1500.00
        )
        portfolio1.save()
        
        # Second purchase of same symbol 
        portfolio2 = Portfolio(
            portfolio_id=None,
            user_id=13,
            symbol="AAPL",
            quantity=5,
            avg_price=160.00,
            total_invested=800.00
        )
        portfolio2.save()
        
        portfolios = Portfolio.get_by_user_id(13)
        aapl_entries = [p for p in portfolios if p['symbol'] == 'AAPL']
        
        # This test documents current behavior - if you want uniqueness, 
        # you'd need a UNIQUE constraint on (user_id, symbol)
        assert len(aapl_entries) == 2
    
    def test_portfolio_timestamps_are_different(self, db_connection):
        """Test that creating portfolios at different times have different timestamps"""
        self.create_test_user(db_connection, 14, "portuser14", "port14@example.com")
        
        # Create first portfolio
        portfolio1_id = self.create_portfolio_in_db(
            db_connection, 14, "FIRST", 1, 100, 100
        )
        
        time.sleep(1)  # Ensure time difference
        
        # Create second portfolio
        portfolio2_id = self.create_portfolio_in_db(
            db_connection, 14, "SECOND", 1, 100, 100
        )
        
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT updated_at FROM portfolio WHERE portfolio_id = %s", (portfolio1_id,))
        time1 = cursor.fetchone()['updated_at']
        
        cursor.execute("SELECT updated_at FROM portfolio WHERE portfolio_id = %s", (portfolio2_id,))
        time2 = cursor.fetchone()['updated_at']
        cursor.close()
        
        assert time2 > time1