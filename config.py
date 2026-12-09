import os


DEBUG = os.environ.get('DEBUG', '').lower() == 'true'

APPLICATION_SECRET = os.environ.get('APPLICATION_SECRET', '')

HOST = os.environ.get('HOST', '')
PORT = int(os.environ.get('PORT', '5000'))
HTTPS = os.environ.get('HTTPS', '').lower() == 'true'

DB_CONNECTION_STRING = os.environ.get('DB_CONNECTION_STRING', '')
SENTRY_DNS = os.environ.get('SENTRY_DNS', '')
CORS_ORIGINS = os.environ.get('CORS_ORIGINS', '')

CURRENCIES_TO_UPDATE = os.environ.get('CURRENCIES_TO_UPDATE', '')
CURRENCIES_UPDATE_CRONTAB = os.environ.get('CURRENCIES_UPDATE_CRONTAB', '')
UPDATE_CURRENCIES_ON_STARTUP = os.environ.get('UPDATE_CURRENCIES_ON_STARTUP', '').lower() == 'true'