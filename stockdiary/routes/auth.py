from stockdiary.models.db import get_db_connection
from stockdiary.models.users import User
import bcrypt
from flask_login import login_user, current_user, logout_user, login_required
from itsdangerous import URLSafeTimedSerializer
from flask import render_template, redirect, url_for, flash, request, Blueprint, current_app
from stockdiary.forms.auth import LoginForm, RegisterForm
import resend
import os
#password reset
from stockdiary.forms.password_reset import ForgotPasswordForm, ResetPasswordForm
from datetime import datetime, timedelta
#for auth decorator
from functools import wraps
import time
import secrets


auth_bp = Blueprint('auth', __name__)

def generate_verification_token(email):
    """
    Generate a token for email verification
    """
    s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    return s.dumps(email, salt='email-confirm-salt')

def confirm_verification_token(token, expiration=3600):  # 1 hour
    """
    Confirm a token for email verification
    """
    s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    try:
        email = s.loads(token, salt='email-confirm-salt', max_age=expiration)
    except Exception:
        return None  # invalid or expired
    return email





@auth_bp.route("/login", methods=['GET', 'POST'])
def login():
    # If user is already authenticated, redirect to dashboard
    if current_user.is_authenticated and current_user.is_verified:
        return redirect(url_for('main.dashboard'))

    
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data
        password = form.password.data

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user_data = cursor.fetchone()
        cursor.close()
        db.close()

        if user_data and bcrypt.checkpw(password.encode('utf-8'), user_data['password'].encode('utf-8')):
            # Check if user is verified
            if not user_data.get('is_verified'):
                flash("Please verify your email address before logging in.", 'warning')
                return render_template("login.html", form=form)
            
            user = User(user_data['user_id'], user_data['username'], user_data['email'], user_data['password'], user_data.get('is_verified', False), user_data.get('is_admin', False), user_data.get('login_attempts', 0))
            login_user(user)
            
            print(f'{user.username} Logged in successfully!')
            
            return redirect(url_for('main.dashboard'))
        else:
            if(user_data and not user_data.get('is_verified')):
                flash("Please verify your email address before logging in.", 'warning')
            else:
                flash("Invalid email or password", 'danger')

    return render_template("login.html", form=form)

@auth_bp.route("/logout")
@login_required
def logout():
    user = current_user.username
    logout_user()
    flash("Logged out successfully!", "info")
    print(f"{user} has been logged out successfully")
    return redirect(url_for("auth.login"))


@auth_bp.route("/register", methods=['GET', 'POST'])
def register():

    
    #get form data
    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data
        email = form.email.data
        password = form.password.data
        
        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        #Initialize to None for safe cleanup
        db = None
        cursor = None

        try:
            db = get_db_connection()
            cursor = db.cursor()
            cursor.execute(
                "INSERT INTO users (username, email, password, is_verified, login_attempts, is_admin) VALUES (%s, %s, %s, 0, 0, 0)", 
                (username, email, hashed_password)
            )

            # Generate verification token
            token = generate_verification_token(email)
            verify_url = url_for('auth.verify_email', token=token, _external=True)

            try:
                resend.api_key = os.environ["RESEND_API_KEY"]
                # Send verification email
                resend.Emails.send({
                    "from": "StockDiary <verify@stockdiary.app>",
                    "to": email,
                    "subject": "Verify Your Email Address - Stock Diary",
                    "html": f"""
                        <p>Hello,</p>
                        
                        <p>Welcome to Stock Diary! Please verify your email address to activate your account:</p>
                        
                        <p><a href="{verify_url}" style="color: #28a745; font-weight: bold; text-decoration: none;">
                            Click here to verify your email
                        </a></p>
                        
                        <p><strong>Important:</strong> This link expires in an hour.</p>
                        
                        <p style="color: #666; font-size: 14px;">
                            Or copy and paste this link:<br>
                            {verify_url}
                        </p>
                        
                        <p>— The Stock Diary Team</p>
                    """
                })
                flash("Account created! Please check your email to verify your account.", "success")

            except Exception as e:
                print(f"Error sending email: {e}")
                # You might want to auto-verify the user if email fails
                cursor.execute(
                    "UPDATE users SET is_verified = TRUE, verified_at = NOW() WHERE email = %s",
                    (email,)
                )
                flash("Account created! (Email verification skipped due to technical issues)", "warning")

            
            # Commit transaction if no errors
            db.commit()
            return redirect(url_for("auth.login"))
        except Exception as e:
            #Rollback transaction if an error occurs
            db.rollback()
            print(f"Error: {e}")
        
        finally:
            if cursor:
                cursor.close()
            if db:
                db.close()
    
    return render_template("register.html", form=form)

@auth_bp.route('/verify/<token>')
def verify_email(token):
    email = confirm_verification_token(token)
    if not email:
        flash('Invalid or expired verification link.', 'danger')
        return redirect(url_for('main.home'))
    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute(
        "UPDATE users SET is_verified = TRUE, verified_at = NOW() WHERE email = %s",
        (email,)
    )
    db.commit()
    cursor.close()
    db.close()

    flash('Email verified! You can now log in.', 'success')
    return redirect(url_for('auth.login'))



@auth_bp.route("/forgot-password", methods=['GET', 'POST'])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    form = ForgotPasswordForm()
    if form.validate_on_submit():
        email = form.email.data
        
        db = None
        cursor = None
        
        try:
            db = get_db_connection()
            cursor = db.cursor(dictionary=True)
            cursor.execute("SELECT * FROM users WHERE email = %s AND is_verified = 1", (email,))
            user_data = cursor.fetchone()
            
            if user_data:
                # Generate unique token
                s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
                unique_data = {
                    'email': email,
                    'timestamp': time.time(),
                    'random': secrets.token_hex(16)
                }
                token = s.dumps(unique_data, salt='password-reset-salt')
                expires_at = datetime.now() + timedelta(hours=1)
                
                # Mark old tokens as used
                print(f"Before UPDATE - Invalidating tokens for user_id: {user_data['user_id']}")
                cursor.execute(
                    "UPDATE password_resets SET used = 1 WHERE user_id = %s AND used = 0",
                    (user_data['user_id'],)
                )
                rows_updated = cursor.rowcount
                print(f"UPDATE affected {rows_updated} row(s)")

                db.commit()
                
                # Check what's in DB right after UPDATE but before INSERT
                cursor.execute(
                    "SELECT reset_id, used FROM password_resets WHERE user_id = %s",
                    (user_data['user_id'],)
                )
                tokens_after_update = cursor.fetchall()
                print(f"After UPDATE: {tokens_after_update}")
                
                # Insert new token
                print(f"Inserting new token for user_id: {user_data['user_id']}")
                cursor.execute(
                    "INSERT INTO password_resets (user_id, token, expires_at, used) VALUES (%s, %s, %s, 0)",
                    (user_data['user_id'], token, expires_at)
                )
                new_reset_id = cursor.lastrowid
                print(f"Inserted new token with reset_id: {new_reset_id}")
                
                # Check what's in DB after INSERT but before COMMIT
                cursor.execute(
                    "SELECT reset_id, used FROM password_resets WHERE user_id = %s",
                    (user_data['user_id'],)
                )
                tokens_before_commit = cursor.fetchall()
                print(f"Before COMMIT: {tokens_before_commit}")
                
                # Commit
                db.commit()
                print("Changes committed")
                
                # Check what's in DB after COMMIT (with fresh query)
                cursor.execute(
                    "SELECT reset_id, used FROM password_resets WHERE user_id = %s",
                    (user_data['user_id'],)
                )
                tokens_after_commit = cursor.fetchall()
                print(f"After COMMIT: {tokens_after_commit}")
                
                # Send email
                reset_url = url_for('auth.reset_password', token=token, _external=True)
                try:
                    resend.api_key = os.environ["RESEND_API_KEY"]
                    resend.Emails.send({
                        "from": "StockDiary <noreply@stockdiary.app>",
                        "to": [email],
                        "subject": "Password Reset Request - Stock Diary",
                        "html": f"""
                            <p>Hello,</p>
                            
                            <p>You requested to reset your Stock Diary password. Click the link below to proceed:</p>
                            
                            <p><a href="{reset_url}" style="color: #007bff; font-weight: bold;">Reset My Password</a></p>
                            
                            <p><strong>Note:</strong> This link expires in 1 hour. If you didn't request this, please disregard this email.</p>
                            
                            <p style="color: #666; font-size: 14px;">
                                If the link above doesn't work, copy and paste this URL:<br>
                                {reset_url}
                            </p>
                            
                            <p>— The Stock Diary Team</p>
                        """
                    })
                    print("Email sent successfully")
                except Exception as e:
                    print(f"Email error: {e}")
            
        except Exception as e:
            if db:
                db.rollback()
                print(f"ROLLED BACK due to error: {e}")
            print(f"Error in forgot_password: {e}")
            import traceback
            traceback.print_exc()
        
        finally:
            if cursor:
                cursor.close()
            if db:
                db.close()
        
        flash("If an account with that email exists, a password reset link has been sent.", "info")
        return redirect(url_for('auth.login'))
    
    return render_template("forgot_password.html", form=form)

@auth_bp.route("/reset-password/<token>", methods=['GET', 'POST'])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    # Verify token signature first
    s = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    try:
        # FIX: Extract data dictionary instead of just email
        data = s.loads(token, salt='password-reset-salt', max_age=3600)
        
        # Handle both old format (string) and new format (dict)
        if isinstance(data, dict):
            email = data['email']
        else:
            email = data  # Backward compatibility with old tokens
    except:
        flash("Invalid or expired reset link.", 'danger')
        return redirect(url_for('auth.forgot_password'))
    
    db = None
    cursor = None
    
    try:
        # Check if token exists and is valid in database
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        cursor.execute("""
            SELECT pr.*, u.user_id 
            FROM password_resets pr 
            JOIN users u ON pr.user_id = u.user_id 
            WHERE pr.token = %s AND pr.used = 0 AND pr.expires_at > NOW() AND u.email = %s
        """, (token, email))
        
        token_data = cursor.fetchone()
        
        if not token_data:
            flash("Invalid or expired reset link.", 'danger')
            return redirect(url_for('auth.forgot_password'))
        
        form = ResetPasswordForm()
        if form.validate_on_submit():
            # Update password
            hashed_password = bcrypt.hashpw(form.password.data.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            
            cursor.execute(
                "UPDATE users SET password = %s WHERE user_id = %s",
                (hashed_password, token_data['user_id'])
            )
            
            # Mark token as used
            cursor.execute(
                "UPDATE password_resets SET used = 1, used_at = NOW() WHERE reset_id = %s",
                (token_data['reset_id'],)
            )
            
            db.commit()
            
            flash("Password reset successfully! You can now log in with your new password.", "success")
            return redirect(url_for('auth.login'))
        
        return render_template("reset_password.html", form=form, token=token)
    
    except Exception as e:
        if db:
            db.rollback()
        print(f"Error in reset_password: {e}")
        flash("An error occurred. Please try again.", 'danger')
        return redirect(url_for('auth.forgot_password'))
    
    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()


# Add admin decorator function
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash("Access denied. Admin privileges required.", "danger")
            return redirect(url_for('main.dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@auth_bp.route("/admin")
@login_required
@admin_required
def admin_dashboard():
    """Admin dashboard with statistics"""
    stats = User.get_user_stats()
    return render_template("admin/dashboard.html", stats=stats)

@auth_bp.route("/admin/users")
@login_required
@admin_required
def admin_users():
    """Admin user management page"""
    print(f"=== ADMIN VIEWING USERS ===")
    print(f"Current admin: {current_user.username} (ID: {current_user.id})")
    
    users = User.get_all_users()
    
    for user in users:
        print(f"User: {user['username']}, Email: {user['email']}, Verified: {user['is_verified']}")
    
    print("=== END USER LIST ===")
    
    return render_template("admin/users.html", users=users)

@auth_bp.route("/admin/user/<int:user_id>/toggle-admin", methods=['POST'])
@login_required
@admin_required
def toggle_admin(user_id):
    """Toggle admin status for a user"""
    if current_user.id == user_id:
        flash("You cannot modify your own admin status.", "warning")
        return redirect(url_for('auth.admin_users'))
    
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    
    # Get current admin status
    cursor.execute("SELECT is_admin FROM users WHERE user_id = %s", (user_id,))
    user = cursor.fetchone()
    
    if user:
        new_status = 0 if user['is_admin'] else 1
        cursor.execute("UPDATE users SET is_admin = %s WHERE user_id = %s", (new_status, user_id))
        db.commit()
        
        action = "granted" if new_status else "revoked"
        flash(f"Admin privileges {action} for user.", "success")
    
    cursor.close()
    db.close()
    return redirect(url_for('auth.admin_users'))

@auth_bp.route("/admin/user/<int:user_id>/delete", methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    """Delete a user (admin only)"""
    if current_user.id == user_id:
        flash("You cannot delete your own account.", "warning")
        return redirect(url_for('auth.admin_users'))
    
    db = get_db_connection()
    cursor = db.cursor()
    
    try:
        cursor.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
        db.commit()
        flash("User deleted successfully.", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error deleting user: {str(e)}", "danger")
    
    cursor.close()
    db.close()
    return redirect(url_for('auth.admin_users'))



