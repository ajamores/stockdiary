### This runs the application

# from __init__ import create_app    # can now import straight from stockdiary package
from stockdiary import create_app
from stockdiary.models.db import init_database
from dotenv import load_dotenv
import os

# Smart environment detection
if 'PYTHONANYWHERE_DOMAIN' in os.environ:
    load_dotenv('../.env.pythonanywhere')
    print("Loading PythonAnywhere environment...")
    environment = 'pythonanywhere'
    print("Environment: " + environment)
    print(("Python DB HOST: " + os.environ['DB_HOST']))
    print(("Python DB USER: " + os.environ['DB_USER']))
    print(("Python DB NAME: " + os.environ['DB_NAME']))
    print(("FLASK_ENV: " + os.environ['FLASK_ENV'] ))
else:
    # We're running locally - use local .env
    load_dotenv()
    os.environ['FLASK_ENV'] = 'default'
    print("Loading local environment...")
    print(f"flask_env: {os.environ['FLASK_ENV']}")
    environment = 'default'

app = create_app()

# config = {
#     'development': DevelopmentConfig,
#     'production': ProductionConfig,
#     'testing': TestingConfig,
#     'default': DevelopmentConfig
# }
# init_database() # you can specify the config name here. blank for default

# Determine environment, default to 'default'
environment = os.environ.get('FLASK_ENV', 'default')
init_database(environment)

# Run the Flask application
if __name__ == "__main__":
    if environment == 'pythonanywhere' or environment == 'production':
        app.run(host='0.0.0.0', port=5000, debug=False)
    else:
        app.run(debug=True) # Run the Flask application in debug mode