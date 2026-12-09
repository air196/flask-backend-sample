import os


def __get_bool__(variable_name: str):
    return os.environ.get(variable_name, '').lower() == 'true'

def __get_int__(variable_name: str, default_value: int):
    return int(os.environ.get(variable_name, default_value.__str__()))

def __get_str__(variable_name: str, default_value: str = ''):
    return os.environ.get(variable_name, default_value)


DEBUG = __get_bool__('DEBUG')

APPLICATION_SECRET = __get_str__('APPLICATION_SECRET')

HOST = __get_str__('HOST', '')
PORT = __get_int__('PORT', 5000)
HTTPS = __get_bool__('HTTPS')

DB_CONNECTION_STRING = __get_str__('DB_CONNECTION_STRING', '')
SENTRY_DNS = __get_str__('SENTRY_DNS', '')
CORS_ORIGINS = __get_str__('CORS_ORIGINS', '')

CURRENCIES_TO_UPDATE = __get_str__('CURRENCIES_TO_UPDATE', '')
CURRENCIES_UPDATE_CRONTAB = __get_str__('CURRENCIES_UPDATE_CRONTAB', '')
UPDATE_CURRENCIES_ON_STARTUP = __get_bool__('UPDATE_CURRENCIES_ON_STARTUP')