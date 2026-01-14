import mysql.connector
from stockdiary.config import config
import os

def get_db_connection(config_name='default'):
    """Get database connection for any config"""

    print(f"\nUSING OS.ENVIRON: {os.environ.get('FLASK_ENV')}")
    environment = os.environ.get('FLASK_ENV', 'default')

    if environment == 'pythonanywhere':
        config_name = 'pythonanywhere'
    elif environment == 'testing':
        config_name = 'testing'
    else:
        config_name = 'default'
     
    
    print(f" Connecting to {config_name} database...")
    
    try:
        cfg = config[config_name]
        
        db = mysql.connector.connect(
            host=cfg.DB_HOST,
            user=cfg.DB_USER,
            password=cfg.DB_PASSWORD,
            database=cfg.DB_NAME
        )
        
        if db.is_connected():
            print(f"✅ Connected to {config_name} database")
        
        return db
        
    except mysql.connector.Error as err:
        print(f"❌ Error connecting to database: {err}")
        raise

def init_database(config_name = 'default'):
    """
    Initalize database, note that it checks to see if tables are present and if not, produces them 
    accordingly. Made this was in order to transition between different environments
    """

    
    db = get_db_connection(config_name)
    cursor = db.cursor()

    try:
        #Check if users table exists first
        cursor.execute("SHOW TABLES LIKE 'users'")
        if not cursor.fetchone():
            # Create users table if it does not exist
            cursor.execute("""
                CREATE TABLE users (
                    user_id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(20) NOT NULL UNIQUE,
                    email VARCHAR(255) NOT NULL UNIQUE,
                    password VARCHAR(128) NOT NULL,
                    is_verified TINYINT DEFAULT 0,
                    verified_at DATETIME DEFAULT NULL,
                    is_admin TINYINT DEFAULT 0,
                    login_attempts INT DEFAULT 0
                )
            """)
            db.commit()
            print("Users table created successfully!")
        else:
            print("Users table already exists.")

        # ==================== PASSWORD RESET TABLE ====================
        cursor.execute("SHOW TABLES LIKE 'password_resets'")
        if not cursor.fetchone():
            cursor.execute("""
                CREATE TABLE password_resets (
                    reset_id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    token VARCHAR(255) NOT NULL UNIQUE,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    expires_at DATETIME NOT NULL,
                    used TINYINT DEFAULT 0,
                    used_at DATETIME DEFAULT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    INDEX idx_token (token),
                    INDEX idx_expires (expires_at)
                )
            """)
            db.commit()
            print("Password resets table created successfully!")
        else:
            print("Password resets table already exists.")

        # Check if entries table exists 
        cursor.execute("SHOW TABLES LIKE 'entries'")
        if not cursor.fetchone():
            # Create entries table if it does not exist
            cursor.execute("""
                CREATE TABLE entries (
                    entry_id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    entry_type ENUM('buy', 'sell') NOT NULL,
                    symbol VARCHAR(10),
                    quantity INT NULL,
                    price DECIMAL(10, 2) NULL,
                    amount DECIMAL(10, 2) NOT NULL,
                    currency VARCHAR(3) DEFAULT NULL,
                    entry_date DATE NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    notes VARCHAR(255),
                    -- Cascading deletes: if user is deleted from users table, delete their entries as well 
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    -- Added for faster queries
                    INDEX idx_user_date (user_id, entry_date DESC),
                    INDEX idx_user_symbol (user_id, symbol)
                )
            """)
            db.commit()
            print("Entries table created successfully!")
        else:
            print("Entries table already exists.")

        
        #Check if portfolio table exists 
        cursor.execute("SHOW TABLES LIKE 'portfolio'")
        if not cursor.fetchone():
            # Create portfolio table if it does not exist
            cursor.execute("""
                CREATE TABLE portfolio (
                    portfolio_id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    symbol VARCHAR(10) NOT NULL,
                    quantity INT NOT NULL,
                    avg_price DECIMAL(10, 2) NOT NULL,
                    currency VARCHAR(3) DEFAULT NULL,
                    total_invested DECIMAL(10, 2) NOT NULL,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    -- Cascading deletes: if user is deleted from users table, delete their portfolio as well 
                    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                    -- Added for faster queries
                    INDEX idx_user_id (user_id)
                )
            """)
            db.commit()
            print("Portfolio table created successfully!")
        else:
            print("Portfolio table already exists.")


    except mysql.connector.Error as err:
        print(f"Error creating tables: {err}")
    finally:
        cursor.close()
        db.close()
    


    