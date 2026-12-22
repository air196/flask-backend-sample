from datetime import datetime, timedelta

import config

import asyncio

from apiflask import APIFlask, APIBlueprint
from flask import make_response
from flask_limiter import Limiter, RateLimitExceeded
from flask_limiter.util import get_remote_address

from flask_cors import CORS

from http import HTTPStatus
from .errors import BadRequestException, EntityNotFoundException, IntegrationException
from sqlalchemy.exc import StatementError
from apiflask.exceptions import _ValidationError as ValidationError

import sentry_sdk

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from .models import EntitiesToRemoveDTO, PaginatedResult, DepartmentToAddDTO, DepartmentDTO, DepartmentsFilterDTO, EmployeeToAddDTO, EmployeeDTO, EmployeesFilterDTO, CurrenciesFilterDTO, CurrenciesResultDTO
from .business import add_department, get_departments, remove_departments, add_employee, get_employees, remove_employees, get_currency_values, update_currencies


app = APIFlask(__name__
               , title='Шаблонный проект Flask'
               , version='0.1.0'
               , docs_path='/docs'
               , spec_path='/openapi.json'
               )
app.config.from_mapping({
    'JSON_AS_ASCII': False,
    'PROPAGATE_EXCEPTIONS': True,
    'SECRET_KEY': config.APPLICATION_SECRET
})
app.url_map.strict_slashes = False
app.json.ensure_ascii = False

if config.CORS_ORIGINS:
    CORS(app, origins=config.CORS_ORIGINS.split(';'))

if config.SENTRY_DNS:
    sentry_sdk.init(config.SENTRY_DNS)

limiter = Limiter(get_remote_address, app=app, storage_uri='memory://', enabled=not config.DEBUG)


@app.errorhandler(BadRequestException)
def bad_request_error_handler(ex: BadRequestException):
    return make_response(ex.__str__(), HTTPStatus.BAD_REQUEST)

@app.errorhandler(RateLimitExceeded)
def rate_limit_exceeded_error_handler(ex: RateLimitExceeded):
    return make_response('Превышен лимит запросов. Пожалуйста, попробуйте позже.', HTTPStatus.TOO_MANY_REQUESTS)

@app.errorhandler(EntityNotFoundException) # например, если не найден отдел по идентификатору -1, то считаем, что параметры запроса были переданы некорректно
def entity_not_found_error_handler(ex: EntityNotFoundException):
    return make_response(ex.__str__(), HTTPStatus.BAD_REQUEST)

@app.errorhandler(ValidationError)
def validation_error_handler(ex: ValidationError):
    return make_response(ex.__dict__, ex.status_code)

@app.errorhandler(StatementError)
def statement_error_handler(ex: StatementError):
    return make_response(ex.__str__(), HTTPStatus.BAD_REQUEST)

@app.errorhandler(IntegrationException)
def integration_error_handler(ex: IntegrationException):
    sentry_sdk.capture_exception(ex)
    return make_response(ex.__str__(), HTTPStatus.INTERNAL_SERVER_ERROR)

@app.errorhandler(Exception)
def error_handler(ex: Exception):
    sentry_sdk.capture_exception(ex)
    return make_response(ex.__str__(), HTTPStatus.INTERNAL_SERVER_ERROR)



root_bp = APIBlueprint('Root', 'Root', url_prefix='/')

@root_bp.route('/health', methods=['GET'])
def health():
    return 'OK', HTTPStatus.OK


api_bp = APIBlueprint('API', 'API', url_prefix='/api')

emp_bp = APIBlueprint('Employees', 'Employees', url_prefix='/employees')

GET_EMPLOYEES_DATA_LIMIT = '10/minute'
CHANGE_EMPLOYEES_DATA_LIMIT = '30/minute'

@emp_bp.route('/add_department', methods=['POST'])
@emp_bp.input(DepartmentToAddDTO, arg_name='department')
@emp_bp.output(DepartmentDTO)
async def add_department_view(department: DepartmentToAddDTO):
    with limiter.limit(CHANGE_EMPLOYEES_DATA_LIMIT):
        return (await add_department(department)).model_dump(mode='json')

@emp_bp.route('/get_departments', methods=['POST'])
@emp_bp.input(DepartmentsFilterDTO, arg_name='filter')
@emp_bp.output(PaginatedResult[DepartmentDTO])
async def get_departments_view(filter: DepartmentsFilterDTO):
    with limiter.limit(GET_EMPLOYEES_DATA_LIMIT):
        return (await get_departments(filter)).model_dump(mode='json')

@emp_bp.route('/remove_departments', methods=['POST'])
@emp_bp.input(EntitiesToRemoveDTO, arg_name='departments_to_remove')
async def remove_departments_view(departments_to_remove: EntitiesToRemoveDTO):
    with limiter.limit(CHANGE_EMPLOYEES_DATA_LIMIT):
        await remove_departments(departments_to_remove)
        return make_response()

@emp_bp.route('/add_employee', methods=['POST'])
@emp_bp.input(EmployeeToAddDTO, arg_name='employee')
@emp_bp.output(EmployeeDTO)
async def add_employee_view(employee: EmployeeToAddDTO):
    with limiter.limit(CHANGE_EMPLOYEES_DATA_LIMIT):
        return (await add_employee(employee)).model_dump(mode='json')

@emp_bp.route('/get_employees', methods=['POST'])
@emp_bp.input(EmployeesFilterDTO, arg_name='filter')
@emp_bp.output(PaginatedResult[EmployeeDTO])
async def get_employees_view(filter: EmployeesFilterDTO):
    with limiter.limit(GET_EMPLOYEES_DATA_LIMIT):
        return (await get_employees(filter)).model_dump(mode='json')

@emp_bp.route('/remove_employees', methods=['POST'])
@emp_bp.input(EntitiesToRemoveDTO, arg_name='employees_to_remove')
async def remove_employees_view(employees_to_remove: EntitiesToRemoveDTO):
    with limiter.limit(CHANGE_EMPLOYEES_DATA_LIMIT):
        await remove_employees(employees_to_remove)
        return make_response()


curr_bp = APIBlueprint('Currencies', 'Currencies', url_prefix='/currencies')

GET_CURRENCIES_DATA_LIMIT = '100/hour'

@curr_bp.route('/get_currency_values', methods=['POST'])
@curr_bp.input(CurrenciesFilterDTO, arg_name='filter')
@curr_bp.output(CurrenciesResultDTO)
async def get_currency_values_view(filter: CurrenciesFilterDTO):
    with limiter.limit(GET_CURRENCIES_DATA_LIMIT):
        return (await get_currency_values(filter)).model_dump(mode='json')


api_bp.register_blueprint(emp_bp)

api_bp.register_blueprint(curr_bp)

root_bp.register_blueprint(api_bp)

app.register_blueprint(root_bp)


def update_currencies_bg_task():
    print(f'Обновление курсов валют: {datetime.now().strftime('%H:%M:%S')}')
    try:
        asyncio.run(update_currencies())
    except Exception as ex:
        print(f'Ошибка обновления: {ex.__str__()}')
        sentry_sdk.capture_exception(ex)
    else:
        print('Курсы валют обновлены успешно')

scheduler = BackgroundScheduler()

if config.CURRENCIES_UPDATE_CRONTAB:
        scheduler.add_job(update_currencies_bg_task,
                          id='update_currencies',
                          replace_existing=True,
                          trigger=CronTrigger.from_crontab(config.CURRENCIES_UPDATE_CRONTAB)
                          )
        scheduler.start()

if config.UPDATE_CURRENCIES_ON_STARTUP:
    update_currencies_bg_task()