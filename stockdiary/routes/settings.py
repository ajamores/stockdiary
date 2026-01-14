from flask import render_template, Blueprint, redirect, url_for, flash, request
from flask_login import login_required, current_user
from stockdiary.models.db import get_db_connection
import bcrypt

settings_bp = Blueprint('settings', __name__)

@settings_bp.route("/settings", methods=['GET', 'POST'])
@login_required
def settings():
    """
    Settings page, user can reset password from here as well 
    """
    if request.method == 'POST':
        action = request.form.get('action')
        
        # Handle password change
        if action == 'change_password':
            current_password = request.form.get('current_password')
            new_password = request.form.get('new_password')
            confirm_password = request.form.get('confirm_password')
            
            # Validate passwords
            if new_password != confirm_password:
                flash('New passwords do not match', 'danger')
                return redirect(url_for('settings.settings'))
            
            # Verify current password
            db = get_db_connection()
            cursor = db.cursor(dictionary=True)
            cursor.execute("SELECT password FROM users WHERE user_id = %s", (current_user.id,))
            user_data = cursor.fetchone()
            
            if user_data and bcrypt.checkpw(current_password.encode('utf-8'), user_data['password'].encode('utf-8')):
                # Hash and update new password
                hashed_password = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                cursor.execute("UPDATE users SET password = %s WHERE user_id = %s", 
                             (hashed_password, current_user.id))
                db.commit()
                flash('Password changed successfully!', 'success')
            else:
                flash('Current password is incorrect', 'danger')
            
            cursor.close()
            db.close()
            return redirect(url_for('settings.settings'))
        
        # Handle email change
        elif action == 'change_email':
            new_email = request.form.get('new_email')
            password = request.form.get('password')
            
            # Verify password
            db = get_db_connection()
            cursor = db.cursor(dictionary=True)
            cursor.execute("SELECT password FROM users WHERE user_id = %s", (current_user.id,))
            user_data = cursor.fetchone()
            
            if user_data and bcrypt.checkpw(password.encode('utf-8'), user_data['password'].encode('utf-8')):
                # Check if email already exists
                cursor.execute("SELECT * FROM users WHERE email = %s AND user_id != %s", 
                             (new_email, current_user.id))
                if cursor.fetchone():
                    flash('Email already in use', 'danger')
                else:
                    cursor.execute("UPDATE users SET email = %s WHERE user_id = %s", 
                                 (new_email, current_user.id))
                    db.commit()
                    flash('Email updated successfully!', 'success')
            else:
                flash('Password is incorrect', 'danger')
            
            cursor.close()
            db.close()
            return redirect(url_for('settings.settings'))
        
        # Handle account deletion
        elif action == 'delete_account':
            password = request.form.get('delete_password')
            confirm_text = request.form.get('confirm_delete')
            
            if confirm_text != 'DELETE':
                flash('Please type DELETE to confirm account deletion', 'danger')
                return redirect(url_for('settings.settings'))
            
            # Verify password
            db = get_db_connection()
            cursor = db.cursor(dictionary=True)
            cursor.execute("SELECT password FROM users WHERE user_id = %s", (current_user.id,))
            user_data = cursor.fetchone()
            
            if user_data and bcrypt.checkpw(password.encode('utf-8'), user_data['password'].encode('utf-8')):
                # Delete user (cascade will handle entries and portfolio)
                cursor.execute("DELETE FROM users WHERE user_id = %s", (current_user.id,))
                db.commit()
                cursor.close()
                db.close()
                
                from flask_login import logout_user
                logout_user()
                flash('Account deleted successfully', 'info')
                return redirect(url_for('main.home'))
            else:
                flash('Password is incorrect', 'danger')
                cursor.close()
                db.close()
            
            return redirect(url_for('settings.settings'))
    
    # Get user stats for display
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    
    # Get total entries count
    cursor.execute("SELECT COUNT(*) as count FROM entries WHERE user_id = %s", (current_user.id,))
    entries_count = cursor.fetchone()['count']
    
    # Get portfolio count
    cursor.execute("SELECT COUNT(*) as count FROM portfolio WHERE user_id = %s", (current_user.id,))
    portfolio_count = cursor.fetchone()['count']
    
    # Get account creation date
    cursor.execute("SELECT verified_at FROM users WHERE user_id = %s", (current_user.id,))
    account_created = cursor.fetchone()['verified_at']
    
    cursor.close()
    db.close()
    
    return render_template("settings.html", 
                         user=current_user,
                         entries_count=entries_count,
                         portfolio_count=portfolio_count,
                         account_created=account_created)