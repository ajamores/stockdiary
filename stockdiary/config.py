import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    
    SECRET_KEY = os.environ.get('SECRET_KEY', 'fallback-secret-key')
    RESEND_API_KEY = os.environ.get('RESEND_API_KEY')

    #DB config variables
    DB_HOST = os.environ.get('DB_HOST', 'localhost') 
    DB_USER = os.environ.get('DB_USER', 'root')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', '')
    DB_NAME = os.environ.get('DB_NAME', 'stock_diary')

class DevelopmentConfig(Config):
    DEBUG = True
    CACHE_TYPE = 'FileSystemCache'
    CACHE_DIR = './instance/cache'  # Local cache path
    CACHE_DEFAULT_TIMEOUT = 300
    
class ProductionConfig(Config):
    DEBUG = False

class TestingConfig(Config):
    TESTING = True
    DEBUG = True
    # Use environment variable if set (for CI/CD, team development), 
    # otherwise default to 'test_stock_diary' for local development
    # prepares for future team development and environment if need be
    # this is good CONFIGURATION FLEXABILITY PRACTICE
    DB_NAME = os.environ.get('TEST_DB_NAME', 'test_stock_diary')

class CSUNIXConfig(Config):
    DEBUG = False
    DB_HOST = 'localhost'
    DB_USER = 'sa000315902'
    DB_PASSWORD = 'password'
    DB_NAME = 'sa000315902'

class PythonAnywhereConfig(Config):
    DEBUG = False
    DB_HOST = os.environ.get('DB_HOST')
    DB_USER = os.environ.get('DB_USER')
    DB_PASSWORD = os.environ.get('DB_PASSWORD')
    DB_NAME = os.environ.get('DB_NAME')
    CACHE_DIR = '/home/stockdiaryapp/capstone-project-ajamores/stockdiary/cache'
  
    



config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig,
    'csunix': CSUNIXConfig,
    'pythonanywhere': PythonAnywhereConfig
}

