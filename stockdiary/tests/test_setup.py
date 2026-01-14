# test_connection.py
import mysql.connector

try:
    db = mysql.connector.connect(
        host='localhost',
        user='root',  # Your MySQL user
        password='',  # Your MySQL password (if any)
    )
    cursor = db.cursor()
    cursor.execute("CREATE DATABASE IF NOT EXISTS test_stock_diary")
    cursor.execute("USE test_stock_diary")
    print("✅ Test database connection works!")
    cursor.close()
    db.close()
except Exception as e:
    print(f"❌ Error: {e}")