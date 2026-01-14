# tests/models/test_entry_update.py
import pytest
import bcrypt
from datetime import date
from decimal import Decimal
from stockdiary.models.entries import Entry


class TestEntryUpdate:
    """Test Entry update method specifically"""
    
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
    
    def test_update_entry_basic(self, db_connection):
        """Test basic entry update without portfolio changes"""
        # First create a user
        self.create_test_user(db_connection, 1, "updateuser1", "update1@example.com")
        
        # Create an entry
        entry = Entry(
            user_id=1,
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
        
        # Update the entry (same symbol, so portfolio should recalculate)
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
    
    def test_update_entry_change_symbol(self, db_connection):
        """Test updating entry with symbol change (should move portfolio)"""
        # First create a user
        self.create_test_user(db_connection, 2, "updateuser2", "update2@example.com")
        
        # Create an entry for AAPL
        entry = Entry(
            user_id=2,
            entry_type='buy',
            amount=1500.00,
            entry_date=date(2024, 1, 10),
            symbol="AAPL",
            quantity=10,
            price=150.00,
            currency="USD"
        )
        entry_id = entry.save()
        
        # Verify AAPL portfolio exists
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 2 AND symbol = 'AAPL'")
        aapl_portfolio = cursor.fetchone()
        assert aapl_portfolio is not None
        assert aapl_portfolio['quantity'] == 10
        cursor.close()
        
        # Update entry to change symbol to GOOGL
        entry.symbol = "GOOGL"
        entry.quantity = 5
        entry.price = 300.00
        entry.amount = 1500.00
        
        result = entry.update()
        assert result is True
        
        # Verify AAPL portfolio was removed
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 2 AND symbol = 'AAPL'")
        aapl_portfolio_after = cursor.fetchone()
        assert aapl_portfolio_after is None
        
        # Verify GOOGL portfolio was created
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 2 AND symbol = 'GOOGL'")
        googl_portfolio = cursor.fetchone()
        assert googl_portfolio is not None
        assert googl_portfolio['quantity'] == 5
        assert googl_portfolio['avg_price'] == Decimal('300.00')
        cursor.close()
    
    def test_update_entry_with_multiple_entries_same_symbol(self, db_connection):
        """Test updating one entry when multiple entries exist for same symbol
        Helped me discover a bug. 
        """
        # First create a user
        self.create_test_user(db_connection, 3, "updateuser3", "update3@example.com")
        
        # Create two entries for GOOGL
        entry1 = Entry(
            user_id=3,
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
            user_id=3,
            entry_type='buy',
            amount=1500.00,
            entry_date=date(2024, 1, 15),
            symbol="GOOGL",
            quantity=5,
            price=300.00,
            currency="USD"
        )
        entry2.save()
        
        # Verify portfolio has correct average 
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 3 AND symbol = 'GOOGL'")
        portfolio_before = cursor.fetchone()
        assert portfolio_before['quantity'] == 10
        assert portfolio_before['avg_price'] == Decimal('250.00')
        cursor.close()
        
        # Update first entry to have different quantity/price
        entry1.quantity = 8
        entry1.price = 250.00
        entry1.amount = 2000.00
        
        result = entry1.update()
        assert result is True
        
        # Verify portfolio was recalculated correctly (8@250 + 5@300 = 13@269.23)
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 3 AND symbol = 'GOOGL'")
        portfolio_after = cursor.fetchone()
        
        assert portfolio_after['quantity'] == 13
        assert float(portfolio_after['avg_price']) == pytest.approx(269.23, 0.01)
        assert portfolio_after['total_invested'] == Decimal('3500.00')
        cursor.close()
    
    def test_update_entry_remove_quantity_to_zero(self, db_connection):
        """Test updating entry to remove all quantity (should delete portfolio)"""
        # First create a user
        self.create_test_user(db_connection, 4, "updateuser4", "update4@example.com")
        
        # Create an entry
        entry = Entry(
            user_id=4,
            entry_type='buy',
            amount=1500.00,
            entry_date=date(2024, 1, 10),
            symbol="TSLA",
            quantity=10,
            price=150.00,
            currency="USD"
        )
        entry_id = entry.save()
        
        # Verify portfolio exists
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 4 AND symbol = 'TSLA'")
        portfolio_before = cursor.fetchone()
        assert portfolio_before is not None
        cursor.close()
        
        # Update entry to have zero quantity (edge case)
        entry.quantity = 0
        entry.price = 0.00
        entry.amount = 0.00
        
        result = entry.update()
        assert result is True
        
        # Verify portfolio was deleted (no shares remaining)
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 4 AND symbol = 'TSLA'")
        portfolio_after = cursor.fetchone()
        assert portfolio_after is None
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
    
    def test_update_nonexistent_entry(self, db_connection):
        """Test updating non-existent entry raises error"""
        # First create a user
        self.create_test_user(db_connection, 5, "updateuser5", "update5@example.com")
        
        entry = Entry(
            entry_id=999999,  # Non-existent ID
            user_id=5,
            entry_type='buy',
            amount=1000.00,
            entry_date=date(2024, 1, 15),
            symbol="AAPL",
            quantity=10,
            price=100.00
        )
        
        with pytest.raises(ValueError, match="Entry not found or no permission to edit"):
            entry.update()
    
    def test_update_entry_wrong_user(self, db_connection):
        """Test updating entry with wrong user ID raises error"""
        # Create two users
        self.create_test_user(db_connection, 6, "user6", "user6@example.com")
        self.create_test_user(db_connection, 7, "user7", "user7@example.com")
        
        # Create an entry for user 6
        entry = Entry(
            user_id=6,
            entry_type='buy',
            amount=1000.00,
            entry_date=date(2024, 1, 15),
            symbol="AAPL",
            quantity=10,
            price=100.00
        )
        entry_id = entry.save()
        
        # Try to update with wrong user ID
        wrong_user_entry = Entry(
            entry_id=entry_id,
            user_id=7,  # Wrong user
            entry_type='buy',
            amount=1500.00,
            entry_date=date(2024, 1, 15),
            symbol="AAPL",
            quantity=15,
            price=100.00
        )
        
        with pytest.raises(ValueError, match="Entry not found or no permission to edit"):
            wrong_user_entry.update()
    
    def test_update_rollback_on_error(self, db_connection):
        """Test that update method rolls back on database error"""
        # First create a user
        self.create_test_user(db_connection, 8, "updateuser8", "update8@example.com")
        
        # Create an entry
        entry = Entry(
            user_id=8,
            entry_type='buy',
            amount=1000.00,
            entry_date=date(2024, 1, 10),
            symbol="MSFT",
            quantity=5,
            price=200.00,
            currency="USD"
        )
        entry_id = entry.save()
        
        # Store original state
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM entries WHERE entry_id = %s", (entry_id,))
        original_entry = cursor.fetchone()
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 8 AND symbol = 'MSFT'")
        original_portfolio = cursor.fetchone()
        cursor.close()
        
        # Try to update with invalid data (null symbol)
        entry.symbol = None  # This should cause database error
        
        with pytest.raises(Exception):
            entry.update()
        
        # Verify original data is unchanged (rollback worked)
        cursor = db_connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM entries WHERE entry_id = %s", (entry_id,))
        current_entry = cursor.fetchone()
        
        assert current_entry['symbol'] == "MSFT"  # Original symbol
        assert current_entry['quantity'] == 5     # Original quantity
        
        # Verify portfolio is unchanged
        cursor.execute("SELECT * FROM portfolio WHERE user_id = 8 AND symbol = 'MSFT'")
        current_portfolio = cursor.fetchone()
        cursor.close()
        
        assert current_portfolio is not None
        assert current_portfolio['quantity'] == 5