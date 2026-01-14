# routes/entries.py
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from stockdiary.forms.entries import EntryForm
from stockdiary.models.entries import Entry
from stockdiary.services.yfinanceapi import YahooFinanceAPI
import traceback
from datetime import datetime, timedelta



entries_bp = Blueprint('entries', __name__)

@entries_bp.route("/entries")
@login_required
def entries():
    """
     Route to get all entries for particular user 
    
    """
    # Get filter parameters
    search_query = request.args.get('search', '').strip()
    sort_by = request.args.get('sort', 'date_desc')  # 'date_desc', 'date_asc', 'amount_desc', 'amount_asc'
    
    # Get pagination parameter
    page = request.args.get('page', 1, type=int)
    per_page = 5
    
    # Get all entries for the user
    all_entries = Entry.get_by_user_id(current_user.id)
    
    # Apply search filter
    filtered_entries = all_entries
    
    if search_query:
        search_lower = search_query.lower()
        filtered_entries = []
        
        for entry in all_entries:
            # Search in multiple fields
            if (
                # Search in symbol
                (entry.get('symbol') and search_lower in entry['symbol'].lower()) or
                # Search in entry type
                (entry.get('entry_type') and search_lower in entry['entry_type'].lower()) or
                # Search in notes
                (entry.get('notes') and search_lower in entry['notes'].lower()) or
                # Search in amount (convert to string)
                (entry.get('amount') and search_query in str(entry['amount'])) or
                # Search in quantity
                (entry.get('quantity') and search_query in str(entry['quantity'])) or
                # Search in price
                (entry.get('price') and search_query in str(entry['price'])) or
                # Search in date (format: YYYY-MM-DD or any part of it)
                (entry.get('entry_date') and search_query in str(entry['entry_date']))
            ):
                filtered_entries.append(entry)
    
    # Apply sorting
    if sort_by == 'date_asc':
        filtered_entries = sorted(filtered_entries, key=lambda x: (x['entry_date'], x['created_at']))
    elif sort_by == 'amount_desc':
        filtered_entries = sorted(filtered_entries, key=lambda x: float(x['amount']), reverse=True)
    elif sort_by == 'amount_asc':
        filtered_entries = sorted(filtered_entries, key=lambda x: float(x['amount']))
    # 'date_desc' is already the default from the database query
    
    # Calculate pagination
    total_entries = len(filtered_entries)
    total_pages = (total_entries + per_page - 1) // per_page  # Ceiling division
    
    # Get entries for current page
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    paginated_entries = filtered_entries[start_idx:end_idx]
    
    return render_template(
        "entries.html", 
        user=current_user, 
        entries=paginated_entries,
        total_entries=total_entries,
        all_entries_count=len(all_entries),  # Total entries without filters
        page=page,
        total_pages=total_pages,
        per_page=per_page,
        search_query=search_query,
        sort_by=sort_by
    )
@entries_bp.route("/entries/add", methods=['GET', 'POST'])
@login_required
def add_entry():
    """
    Route to add an entry for user
    """
    print("Add entry route reached")

    today = datetime.now().date().isoformat()
    one_year_ago = (datetime.now() - timedelta(days=365)).date().isoformat()
    form = EntryForm()
    
    print(f"=== DEBUG: Request method: {request.method}")
    print(f"=== DEBUG: Form submitted: {form.is_submitted()}")
    print(f"=== DEBUG: Form errors: {form.errors}")

    if form.validate_on_submit():
        # Process the form data
        print("Form is valid, processing data...")
        try:
            service = YahooFinanceAPI()
            validation_result = service.validate_symbol(form.symbol.data)

            if not validation_result or not validation_result.success:
                flash('Invalid stock symbol, Please enter a valid stock symbol', 'entires_error')
                print("Invalid stock symbol - redirecting to add entry page")
                return redirect(url_for('entries.add_entry', form=form))
            
            entry = Entry(
                user_id=current_user.id,
                entry_type=form.entry_type.data,
                amount=form.amount.data,
                entry_date=form.entry_date.data,
                symbol= validation_result.symbol,
                quantity=form.quantity.data ,
                price=form.price.data,
                notes=form.notes.data,
                currency=validation_result.currency
            )

            entry.save()
            flash('Entry added successfully!', 'entries')
            print(f"Entry added: {entry.__dict__}")
            return redirect(url_for('entries.entries'))
        except Exception as e:
            print(f"=== DEBUG: Form validation failed")
            print(f"=== DEBUG: Form errors: {form.errors}")
            print(f"=== DEBUG: Individual field checks:")
            print(f"  - amount: {form.amount.data} (errors: {form.amount.errors})")
            print(f"  - entry_type: {form.entry_type.data} (errors: {form.entry_type.errors})")
            print(f"  - symbol: {form.symbol.data} (errors: {form.symbol.errors})")
            print(f"  - quantity: {form.quantity.data} (errors: {form.quantity.errors})")
            print(f"  - price: {form.price.data} (errors: {form.price.errors})")
            print(f"  - entry_date: {form.entry_date.data} (errors: {form.entry_date.errors})")
            print(f"  - notes: {form.notes.data} (errors: {form.notes.errors})")
            error_details = traceback.format_exc()
            print(error_details)
    
    return render_template("add_entry.html", form=form, min_date=one_year_ago, max_date=today)



@entries_bp.route("/delete/<int:entry_id>", methods=['POST'])
@login_required
def delete_entry(entry_id):
    """
    Delete an entry - must be POST method for safety.
    """
    try:
        # This passes the entry_id from URL and current_user.id
        success = Entry.delete(entry_id, current_user.id)
        
        if success:
            flash('Entry deleted successfully!', 'entries')
        else:
            flash('Entry not found or you do not have permission to delete it.', 'entries_error')
            
    except Exception as e:
        error_details = traceback.format_exc()
        print(error_details)
        flash('Error deleting entry. Please try again.', 'entries_error')
    
    return redirect(url_for('entries.entries'))


@entries_bp.route("/entries/<int:entry_id>/edit", methods=['GET', 'POST'])
@login_required
def edit_entry(entry_id):
    """Edit an existing entry."""
    # Get the entry to edit
    entry_data = Entry.get_entry(entry_id, current_user.id)
    print(f"Entry data: {entry_data}")
    if not entry_data:
        flash('Entry not found or you do not have permission to edit it.', 'entries_error')
        return redirect(url_for('entries.entries'))
    
    form = EntryForm()
    
    # Pre-populate form with existing data on GET request
    if request.method == 'GET':
        form.entry_type.data = entry_data['entry_type']
        form.symbol.data = entry_data['symbol']
        form.quantity.data = entry_data['quantity']
        form.price.data = entry_data['price']
        form.amount.data = entry_data['amount']
        form.entry_date.data = entry_data['entry_date']
        form.notes.data = entry_data.get('notes', '')  # Use .get() in case notes is None
    
    if form.validate_on_submit():
        try:
            # For buy transactions, validate symbol
            if form.entry_type.data == 'buy':
                service = YahooFinanceAPI()
                validation_result = service.validate_symbol(form.symbol.data)
                
                if not validation_result:
                    flash('Route edit_entry: Invalid stock symbol', 'entries_error')
                    return render_template("edit_entry.html", form=form, entry=entry_data)
                
                symbol = validation_result.symbol
                currency = validation_result.currency
            else:
                symbol = form.symbol.data
                currency = entry_data.get('currency', 'USD')
            
            # Create updated entry object
            updated_entry = Entry(
                user_id=current_user.id,
                entry_type=form.entry_type.data,
                amount=form.amount.data,
                entry_date=form.entry_date.data,
                symbol=symbol,
                quantity=form.quantity.data,
                price=form.price.data,
                notes=form.notes.data,
                currency=currency,
                entry_id=entry_id  # Important: include the entry_id for update
            )
            
            # Update the entry
            updated_entry.update()
            flash('Entry updated successfully!', 'success')
            return redirect(url_for('entries.entries'))
            
        except Exception as e:
            error_details = traceback.format_exc()
            print(error_details)
            flash(f'Error updating entry: {str(e)}', 'entries_error')
    
    return render_template("edit_entry.html", form=form, entry=entry_data)


