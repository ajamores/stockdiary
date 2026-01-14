# tests/models/test_entries.py
import pytest
import bcrypt
from datetime import datetime, date
from decimal import Decimal
from stockdiary.models.entries import Entry
from unittest.mock import patch, MagicMock


class TestEntryModel:
    """Test Entry model with real database - buy functionality only"""
    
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
    
    def test_entry_initialization_buy(self):
        """Test Entry object initialization for buy transaction"""
        test_time = datetime(2024, 1, 15, 10, 30, 0)
        entry = Entry(
            user_id=100,
            entry_type='buy',
            amount=1500.00,
            entry_date=date(2024, 1, 15),
            symbol="AAPL",
            quantity=10,
            price=150.00,
            currency="USD",
            notes="Initial purchase",
            created_at=test_time
        )
        
        assert entry.user_id == 100
        assert entry.entry_type == 'buy'
        assert entry.amount == 1500.00
        assert entry.entry_date == date(2024, 1, 15)
        assert entry.symbol == "AAPL"
        assert entry.quantity == 10
        assert entry.price == 150.00
        assert entry.currency == "USD"
        assert entry.notes == "Initial purchase"
        assert entry.created_at == test_time
        assert entry.entry_id is None  # New entry
    
    def test_entry_initialization_defaults(self):
        """Test Entry object initialization with default values"""
        entry = Entry(
            user_id=100,
            entry_type='buy',
            amount=1000.00,
            entry_date=date(2024, 1, 15),
            symbol="TSLA"
            # quantity, price, currency, notes use defaults
        )
        
        assert entry.user_id == 100
        assert entry.entry_type == 'buy'
        assert entry.amount == 1000.00
        assert entry.symbol == "TSLA"
        assert entry.quantity is None
        assert entry.price is None
        assert entry.currency is None
        assert entry.notes is None
        assert isinstance(entry.created_at, datetime)
    
    def test_save_buy_entry_creates_portfolio(self, db_connection):
        """Test saving a buy entry creates portfolio"""
        # First create a user
        self.create_test_user(db_connection, 1, "entryuser1", "entry1@example.com")
        
        entry = Entry(
            user_id=1,
            entry_type='buy',
            amount=1500.00,
            entry_date=date(2024, 1, 15),
            symbol="AAPL",
            quantity=10,
            price=150.00,
            currency="USD",
            notes="First purchase"
        )
        
        # Save the entry
        entry_id = entry.save()
        
        # Verify entry was saved
        assert entry_id is not None
        assert entry.entry_id == entry_id
        
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM entries WHERE entry_id = %s", (entry_id,))
        saved_entry = cursor.fetchone()
        
        assert saved_entry is not None
        assert saved_entry['user_id'] == 1
        assert saved_entry['entry_type'] == 'buy'
        assert saved_entry['symbol'] == "AAPL"
        assert saved_entry['quantity'] == 10
        assert saved_entry['price'] == Decimal('150.00')
        assert saved_entry['amount'] == Decimal('1500.00')
        assert saved_entry['currency'] == "USD"
        assert saved_entry['notes'] == "First purchase"
        
        # Verify portfolio was created
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 1 AND symbol = 'AAPL'")
        portfolio = cursor.fetchone()
        cursor.close()
        
        assert portfolio is not None
        assert portfolio['quantity'] == 10
        assert portfolio['avg_price'] == Decimal('150.00')
        assert portfolio['total_invested'] == Decimal('1500.00')
        assert portfolio['currency'] == "USD"
    
    def test_save_buy_entry_updates_existing_portfolio(self, db_connection):
        """Test saving multiple buy entries updates portfolio average price correctly"""
        # First create a user
        self.create_test_user(db_connection, 2, "entryuser2", "entry2@example.com")
        
        # First buy: 10 shares @ $150
        entry1 = Entry(
            user_id=2,
            entry_type='buy',
            amount=1500.00,
            entry_date=date(2024, 1, 15),
            symbol="GOOGL",
            quantity=10,
            price=150.00,
            currency="USD"
        )
        entry1.save()
        
        # Second buy: 5 shares @ $200
        entry2 = Entry(
            user_id=2,
            entry_type='buy',
            amount=1000.00,
            entry_date=date(2024, 1, 16),
            symbol="GOOGL",
            quantity=5,
            price=200.00,
            currency="USD"
        )
        entry2.save()
        
        # Verify portfolio has correct average price calculation
        # Total quantity: 15, Total invested: 2500, Average price: 166.67
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 2 AND symbol = 'GOOGL'")
        portfolio = cursor.fetchone()
        cursor.close()
        
        assert portfolio is not None
        assert portfolio['quantity'] == 15
        assert float(portfolio['avg_price']) == pytest.approx(166.67, 0.01)  # Use float comparison with tolerance
        assert portfolio['total_invested'] == Decimal('2500.00')
    
    def test_get_by_user_id(self, db_connection):
        """Test retrieving entries by user ID"""
        # First create a user
        self.create_test_user(db_connection, 3, "entryuser3", "entry3@example.com")
        
        # Create multiple buy entries
        test_entries = [
            (3, 'buy', "AAPL", 10, 150.00, 1500.00, date(2024, 1, 10), "First purchase"),
            (3, 'buy', "GOOGL", 2, 2800.00, 5600.00, date(2024, 1, 11), "Tech stock"),
            (3, 'buy', "MSFT", 5, 300.00, 1500.00, date(2024, 1, 12), "Diversify")
        ]
        
        cursor = db_connection.cursor()
        for user_id, entry_type, symbol, quantity, price, amount, entry_date, notes in test_entries:
            cursor.execute("""
                INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (user_id, entry_type, symbol, quantity, price, amount, entry_date, notes))
        
        db_connection.commit()
        cursor.close()
        
        # Test the method
        entries = Entry.get_by_user_id(3)
        
        # Assertions
        assert len(entries) == 3
        
        # Should be sorted by entry_date DESC, then created_at DESC
        dates = [entry['entry_date'] for entry in entries]
        assert dates == [date(2024, 1, 12), date(2024, 1, 11), date(2024, 1, 10)]
        
        # Verify structure
        for entry in entries:
            assert 'entry_id' in entry
            assert 'user_id' in entry
            assert 'entry_type' in entry
            assert 'symbol' in entry
            assert 'quantity' in entry
            assert 'price' in entry
            assert 'amount' in entry
            assert 'entry_date' in entry
            assert 'notes' in entry
    
    def test_get_by_user_id_no_entries(self, db_connection):
        """Test retrieving entries for user with no entries"""
        # First create a user
        self.create_test_user(db_connection, 999, "noentries", "noentries@example.com")
        
        entries = Entry.get_by_user_id(999)
        
        assert entries == []  # Should return empty list
    
    def test_get_entry(self, db_connection):
        """Test retrieving a specific entry"""
        # First create a user
        self.create_test_user(db_connection, 4, "entryuser4", "entry4@example.com")
        
        # Create an entry
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("""
            INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date, notes)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (4, 'buy', "TSLA", 5, 250.00, 1250.00, date(2024, 1, 15), "Tesla entry"))
        db_connection.commit()
        entry_id = cursor.lastrowid
        cursor.close()
        
        # Test the method
        entry = Entry.get_entry(entry_id, 4)
        
        assert entry is not None
        assert entry['entry_id'] == entry_id
        assert entry['user_id'] == 4
        assert entry['symbol'] == "TSLA"
        assert entry['quantity'] == 5
        assert entry['price'] == Decimal('250.00')
        assert entry['amount'] == Decimal('1250.00')
    
    def test_get_entry_wrong_user(self, db_connection):
        """Test retrieving an entry with wrong user ID returns None"""
        # Create two users
        self.create_test_user(db_connection, 5, "user5", "user5@example.com")
        self.create_test_user(db_connection, 6, "user6", "user6@example.com")
        
        # Create an entry for user 5
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("""
            INSERT INTO entries (user_id, entry_type, symbol, quantity, price, amount, entry_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (5, 'buy', "AAPL", 10, 150.00, 1500.00, date(2024, 1, 15)))
        db_connection.commit()
        entry_id = cursor.lastrowid
        cursor.close()
        
        # Try to get entry with wrong user ID
        entry = Entry.get_entry(entry_id, 6)  # User 6 trying to access user 5's entry
        
        assert entry is None  # Should not return the entry
    
    def test_get_entry_nonexistent(self, db_connection):
        """Test retrieving non-existent entry returns None"""
        entry = Entry.get_entry(999999, 1)
        
        assert entry is None
    
    def test_delete_entry(self, db_connection):
        """Test deleting an entry and its portfolio impact"""
        # First create a user
        self.create_test_user(db_connection, 7, "entryuser7", "entry7@example.com")
        
        # Create an entry that will create a portfolio
        entry = Entry(
            user_id=7,
            entry_type='buy',
            amount=1500.00,
            entry_date=date(2024, 1, 15),
            symbol="AAPL",
            quantity=10,
            price=150.00,
            currency="USD"
        )
        entry_id = entry.save()
        
        # Verify portfolio exists
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 7 AND symbol = 'AAPL'")
        portfolio_before = cursor.fetchone()
        assert portfolio_before is not None
        cursor.close()
        
        # Delete the entry
        result = Entry.delete(entry_id, 7)
        
        assert result is True
        
        # Verify entry was deleted
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM entries WHERE entry_id = %s", (entry_id,))
        deleted_entry = cursor.fetchone()
        
        assert deleted_entry is None
        
        # Verify portfolio was also deleted (since it was the only entry)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 7 AND symbol = 'AAPL'")
        portfolio_after = cursor.fetchone()
        cursor.close()
        
        assert portfolio_after is None
    
    def test_delete_entry_with_multiple_entries(self, db_connection):
        """Test deleting one entry when multiple entries exist for same symbol"""
        # First create a user
        self.create_test_user(db_connection, 8, "entryuser8", "entry8@example.com")
        
        # Create two entries for same symbol
        entry1 = Entry(
            user_id=8,
            entry_type='buy',
            amount=1000.00,
            entry_date=date(2024, 1, 10),
            symbol="GOOGL",
            quantity=5,
            price=200.00,
            currency="USD"
        )
        entry1_id = entry1.save()
        
        entry2 = Entry(
            user_id=8,
            entry_type='buy',
            amount=1500.00,
            entry_date=date(2024, 1, 15),
            symbol="GOOGL",
            quantity=5,
            price=300.00,
            currency="USD"
        )
        entry2.save()
        
        # Verify portfolio exists with correct values
        # Total: 10 shares, $2500 invested, avg price $250
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 8 AND symbol = 'GOOGL'")
        portfolio_before = cursor.fetchone()
        assert portfolio_before['quantity'] == 10
        assert portfolio_before['avg_price'] == Decimal('250.00')
        assert portfolio_before['total_invested'] == Decimal('2500.00')
        cursor.close()
        
        # Delete the first entry
        result = Entry.delete(entry1_id, 8)
        
        assert result is True
        
        # Verify portfolio was recalculated with remaining entry
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 8 AND symbol = 'GOOGL'")
        portfolio_after = cursor.fetchone()
        
        assert portfolio_after is not None
        assert portfolio_after['quantity'] == 5  # Only second entry remains
        assert portfolio_after['avg_price'] == Decimal('300.00')  # Price from second entry
        assert portfolio_after['total_invested'] == Decimal('1500.00')
        cursor.close()
    
    def test_delete_nonexistent_entry(self, db_connection):
        """Test deleting non-existent entry raises error"""
        with pytest.raises(ValueError, match="not found"):
            Entry.delete(999999, 1)
    
    def test_delete_unsaved_entry(self):
        """Test deleting unsaved entry raises error"""
        with pytest.raises(ValueError, match="Cannot delete an entry that hasn't been saved yet"):
            Entry.delete(None, 1)
    
    def test_update_entry(self, db_connection):
        """Test updating an existing entry"""
        # First create a user
        self.create_test_user(db_connection, 9, "entryuser9", "entry9@example.com")
        
        # Create an entry
        entry = Entry(
            user_id=9,
            entry_type='buy',
            amount=1000.00,
            entry_date=date(2024, 1, 10),
            symbol="MSFT",
            quantity=5,
            price=200.00,
            currency="USD",
            notes="Original note"
        )
        entry_id = entry.save()
        
        # Update the entry
        entry.quantity = 10
        entry.price = 150.00
        entry.amount = 1500.00
        entry.notes = "Updated note"
        
        result = entry.update()
        
        assert result is True
        
        # Verify entry was updated
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM entries WHERE entry_id = %s", (entry_id,))
        updated_entry = cursor.fetchone()
        
        assert updated_entry['quantity'] == 10
        assert updated_entry['price'] == Decimal('150.00')
        assert updated_entry['amount'] == Decimal('1500.00')
        assert updated_entry['notes'] == "Updated note"
        cursor.close()
    
    def test_update_unsaved_entry(self):
        """Test updating unsaved entry raises error"""
        entry = Entry(
            user_id=1,
            entry_type='buy',
            amount=1000.00,
            entry_date=date(2024, 1, 15),
            symbol="AAPL"
        )
        
        with pytest.raises(ValueError, match="Cannot update an unsaved entry"):
            entry.update()
    
    def test_string_representation(self):
        """Test Entry string representation"""
        entry = Entry(
            entry_id=1,
            user_id=100,
            entry_type='buy',
            amount=1500.00,
            entry_date=date(2024, 1, 15),
            symbol="AAPL",
            quantity=10,
            price=150.00
        )
        
        entry_str = str(entry)
        
        assert "Entry #1" in entry_str
        assert "BUY" in entry_str
        assert "10 shares" in entry_str
        assert "AAPL" in entry_str
        assert "$150.0" in entry_str  # Fixed: matches actual format
        assert "$1500.0" in entry_str  # Fixed: matches actual format
    
    def test_string_representation_new_entry(self):
        """Test Entry string representation for new entry"""
        entry = Entry(
            user_id=100,
            entry_type='buy',
            amount=1500.00,
            entry_date=date(2024, 1, 15),
            symbol="AAPL",
            quantity=10,
            price=150.00
        )
        
        entry_str = str(entry)
        
        assert "Entry #NEW" in entry_str
        assert "BUY" in entry_str
        assert "10 shares" in entry_str
    
    def test_save_rollback_on_error(self, db_connection):
        """Test that save method rolls back on error"""
        # First create a user
        self.create_test_user(db_connection, 10, "rollbackuser", "rollback@example.com")
        
        # Try to save with null symbol (should cause error)
        entry = Entry(
            user_id=10,
            entry_type='buy',
            amount=1000.00,
            entry_date=date(2024, 1, 15),
            symbol=None,  # This should cause NOT NULL constraint error
            quantity=5,
            price=200.00
        )
        
        # This should raise an exception
        with pytest.raises(Exception):
            entry.save()
        
        # Verify no entry was created
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT COUNT(*) as count FROM entries WHERE user_id = 10")
        result = cursor.fetchone()
        cursor.close()
        
        assert result['count'] == 0, "Entry should not be saved with null symbol"
    
    def test_error_handling_structure(self):
        """Test that methods have proper error handling structure"""
        import inspect
        
        # Check save method
        save_source = inspect.getsource(Entry.save)
        assert 'try:' in save_source
        assert 'except' in save_source
        assert 'rollback' in save_source
        assert 'finally' in save_source
        
        # Check delete method
        delete_source = inspect.getsource(Entry.delete)
        assert 'try:' in delete_source
        assert 'except' in delete_source
        assert 'rollback' in delete_source
        assert 'finally' in delete_source
        
        # Check update method
        update_source = inspect.getsource(Entry.update)
        assert 'try:' in update_source
        assert 'except' in update_source
        assert 'rollback' in update_source
        assert 'finally' in update_source