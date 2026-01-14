from flask_login import UserMixin
from stockdiary.models.db import get_db_connection


class User(UserMixin):
    """
    This class holds user information for the login system.
    
    When someone logs in, we create a User object with their data from the database.
    Flask-Login uses this object to keep track of who's logged in.
    
    
    @param user_id: the user's number from the database
    @param username: the name they chose
    @param email: their email address
    @param password: their encrypted password (not storing the real one)
    @param is_verified: whether or not they've verified their email
    
    UserMixin is a helper that gives us some basic functions Flask-Login needs
    to work properly, like checking if a user is logged in.
    """
    def __init__(self, user_id, username, email, password, is_verified=False, is_admin=False, login_attempts=0):
        self.id = user_id
        self.username = username
        self.email = email
        self.password = password
        self.is_verified = is_verified
        self.is_admin = is_admin
        self.login_attempts = login_attempts

        

    
    @staticmethod
    def get_by_id(user_id):
        """
        get user info based on user_id
        
        """
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
        user_data = cursor.fetchone()
        cursor.close()
        db.close()
        
        if user_data:
            return User(
                user_data['user_id'], 
                user_data['username'], 
                user_data['email'], 
                user_data['password'],
                user_data.get('is_verified', False),
                user_data.get('is_admin', False),
                user_data.get('login_attempts', 0)
            )
        return None

    @staticmethod
    def get_all_users():
        """Get all users for admin view"""
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT user_id, username, email, is_verified, is_admin, verified_at FROM users ORDER BY user_id DESC")
        users = cursor.fetchall()
        cursor.close()
        db.close()
        return users

    @staticmethod
    def get_user_stats():
        """Get user statistics for admin dashboard"""
        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        cursor.execute("SELECT COUNT(*) as total_users FROM users")
        total_users = cursor.fetchone()

        cursor.execute("SELECT COUNT(*) as verified_users FROM users WHERE is_verified = 1")
        verified_users = cursor.fetchone()

        cursor.execute("SELECT COUNT(*) as admin_users FROM users WHERE is_admin = 1")
        admin_users = cursor.fetchone()

        cursor.execute("SELECT COUNT(*) as total_entries FROM entries")
        total_entries = cursor.fetchone()

        cursor.close()
        db.close()

        return {
            'total_users': total_users['total_users'],
            'verified_users': verified_users['verified_users'],
            'admin_users': admin_users['admin_users'],
            'total_entries': total_entries['total_entries']
        }



# User loader function (no login_manager import needed here)
def load_user(user_id):
    return User.get_by_id(user_id)

