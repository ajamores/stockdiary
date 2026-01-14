"""
Test entries forms validation
"""
import pytest
from stockdiary.forms.entries import EntryForm
from datetime import datetime, date


class TestEntryForm:
    """Test entry form validation"""
    
    def test_valid_buy_entry(self, app):
        """Test form with valid buy entry data"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'AAPL',
                'quantity': 10,
                'price': 150.50,
                'amount': 1505.00,
                'notes': 'Long term investment'
            })
            
            assert form.validate()
            assert form.entry_type.data == 'buy'
            assert form.symbol.data == 'AAPL'
            assert form.quantity.data == 10
            assert form.price.data == 150.50
    
    def test_valid_sell_entry(self, app):
        """Test form with valid sell entry data"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'sell',
                'entry_date': date(2024, 1, 15),
                'symbol': 'TSLA',
                'quantity': 5,
                'price': 250.75,
                'amount': 1253.75,
                'notes': 'Taking profits'
            })
            
            assert form.validate()
            assert form.entry_type.data == 'sell'
    
    def test_missing_entry_type(self, app):
        """Test form without entry type"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': '',
                'entry_date': date(2024, 1, 15),
                'symbol': 'AAPL',
                'quantity': 10,
                'price': 150.50,
                'amount': 1505.00
            })
            
            assert not form.validate()
            assert 'entry_type' in form.errors
    
    def test_missing_entry_date(self, app):
        """Test form without entry date"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': None,
                'symbol': 'AAPL',
                'quantity': 10,
                'price': 150.50,
                'amount': 1505.00
            })
            
            assert not form.validate()
            assert 'entry_date' in form.errors
    
    def test_missing_symbol(self, app):
        """Test form without symbol"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': '',
                'quantity': 10,
                'price': 150.50,
                'amount': 1505.00
            })
            
            assert not form.validate()
            assert 'symbol' in form.errors
    
    def test_symbol_too_long(self, app):
        """Test symbol that's too long"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'A' * 11,  # 11 characters (max is 10)
                'quantity': 10,
                'price': 150.50,
                'amount': 1505.00
            })
            
            assert not form.validate()
            assert 'symbol' in form.errors
    
    def test_missing_quantity_for_stock(self, app):
        """Test form without quantity for stock trade"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'AAPL',
                'quantity': None,
                'price': 150.50,
                'amount': 1505.00
            })
            
            assert not form.validate()
            assert 'quantity' in form.errors
    
    def test_quantity_zero(self, app):
        """Test quantity of zero"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'AAPL',
                'quantity': 0,
                'price': 150.50,
                'amount': 0.00
            })
            
            assert not form.validate()
            assert 'quantity' in form.errors
    
    def test_quantity_negative(self, app):
        """Test negative quantity"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'AAPL',
                'quantity': -5,
                'price': 150.50,
                'amount': -752.50
            })
            
            assert not form.validate()
            assert 'quantity' in form.errors
    
    def test_missing_price_for_stock(self, app):
        """Test form without price for stock trade"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'AAPL',
                'quantity': 10,
                'price': None,
                'amount': 0.00
            })
            
            assert not form.validate()
            assert 'price' in form.errors
    
    def test_price_zero(self, app):
        """Test price of zero"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'AAPL',
                'quantity': 10,
                'price': 0.00,
                'amount': 0.00
            })
            
            assert not form.validate()
            assert 'price' in form.errors
    
    def test_price_negative(self, app):
        """Test negative price"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'AAPL',
                'quantity': 10,
                'price': -150.50,
                'amount': -1505.00
            })
            
            assert not form.validate()
            assert 'price' in form.errors
    
    def test_amount_zero(self, app):
        """Test amount of zero"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'AAPL',
                'quantity': 10,
                'price': 150.50,
                'amount': 0.00
            })
            
            assert not form.validate()
            assert 'amount' in form.errors
    
    def test_notes_too_long(self, app):
        """Test notes that are too long"""
        with app.test_request_context():
            form = EntryForm()
        form.notes.data = 'A' * 256
        form.entry_type.data = 'buy'
        form.entry_date.data = date(2024, 1, 15)
        form.symbol.data = 'AAPL'
        form.quantity.data = 10
        form.price.data = 150.50
        form.amount.data = 1505.00

        
        assert not form.validate()
        assert 'notes' in form.errors
    
    def test_valid_without_notes(self, app):
        """Test form without notes (optional field)"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'AAPL',
                'quantity': 10,
                'price': 150.50,
                'amount': 1505.00,
                'notes': ''
            })
            
            assert form.validate()
    
    def test_symbol_with_numbers(self, app):
        """Test symbol with numbers (like BRK.B)"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'BRK.B',
                'quantity': 1,
                'price': 350.25,
                'amount': 350.25
            })
            
            assert form.validate()
    
    def test_large_quantity(self, app):
        """Test large quantity value"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'MSFT',
                'quantity': 10000,
                'price': 300.00,
                'amount': 3000000.00
            })
            
            assert form.validate()
    
    def test_high_price(self, app):
        """Test high price value"""
        with app.test_request_context():
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': date(2024, 1, 15),
                'symbol': 'AMZN',
                'quantity': 1,
                'price': 3500.75,
                'amount': 3500.75
            })
            
            assert form.validate()
    
    def test_future_date(self, app):
        """Test with future date (should be allowed)"""
        with app.test_request_context():
            future_date = date(2025, 12, 31)
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': future_date,
                'symbol': 'GOOGL',
                'quantity': 5,
                'price': 2800.00,
                'amount': 14000.00
            })
            
            assert form.validate()
    
    def test_very_old_date(self, app):
        """Test with very old date (should be allowed)"""
        with app.test_request_context():
            old_date = date(1990, 1, 1)
            form = EntryForm(data={
                'entry_type': 'buy',
                'entry_date': old_date,
                'symbol': 'IBM',
                'quantity': 100,
                'price': 50.00,
                'amount': 5000.00
            })
            
            assert form.validate()



