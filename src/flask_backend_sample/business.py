import config

from datetime import date, timedelta

import httpx
import xml.etree.ElementTree as xmlEtree

from .errors import IntegrationException

from .models import EntitiesToRemoveDTO, DepartmentToAddDTO, DepartmentsFIlterDTO, EmployeeToAddDTO, EmployeesFIlterDTO, CurrencyDTO, CurrenciesFilterDTO
from .db import add_department as add_department_db, get_departments as get_departments_db, remove_departments as remove_departments_db, \
add_employee as add_employee_db, get_employees as get_employees_db, remove_employees as remove_employees_db, \
update_currencies as update_currencies_db, get_currency_values as get_currency_values_db, get_actual_currency_value as get_actual_currency_value_db



async def add_department(department: DepartmentToAddDTO):
    return await add_department_db(department)


async def get_departments(filter: DepartmentsFIlterDTO):
    return await get_departments_db(filter)


async def remove_departments(departments: EntitiesToRemoveDTO):
    return await remove_departments_db(departments)


async def add_employee(employee: EmployeeToAddDTO):
    return await add_employee_db(employee)


async def get_employees(filter: EmployeesFIlterDTO):
    return await get_employees_db(filter)


async def remove_employees(employees: EntitiesToRemoveDTO):
    return await remove_employees_db(employees)


async def update_currencies():
    if not config.CURRENCIES_TO_UPDATE:
        raise Exception('Валюты для обновления не заданы')

    currencies_to_update = config.CURRENCIES_TO_UPDATE.upper().split(',')

    currencies_ids: dict[str, str] = {}

    async with httpx.AsyncClient() as client:
        resp = await client.get('https://cbr.ru/scripts/XML_valFull.asp')
        if (resp.status_code != 200):
            raise IntegrationException('Ошибка загрузки справочника валют')

        root = xmlEtree.fromstring(resp.text)
        for child in root:
            cur_code = child.find('ISO_Char_Code').text
            if not cur_code:
                continue
            cur_code = cur_code.upper()
            if cur_code in currencies_to_update:
                cur_id = child.get('ID')
                if cur_id:
                    currencies_ids[cur_code] = cur_id.strip()

    if len(currencies_ids) != len(currencies_to_update):
        raise Exception('Некоторые из валют не найдены в справочнике')
    
    DATE_FORMAT = '%d/%m/%Y'
    START_DATE = date.today().__add__(timedelta(days=-14)).strftime(DATE_FORMAT)
    END_DATE = date.today().strftime(DATE_FORMAT)

    cur_data: list[CurrencyDTO] = []

    for cur_code in currencies_ids.keys():
        cur_id = currencies_ids[cur_code]

        async with httpx.AsyncClient() as client:
            resp = await client.get('https://cbr.ru/scripts/XML_dynamic.asp', params={
                'date_req1': START_DATE,
                'date_req2': END_DATE,
                'VAL_NM_RQ': cur_id
            })
            if (resp.status_code != 200):
                raise IntegrationException('Ошибка загрузки справочника валют')

            root = xmlEtree.fromstring(resp.text)
            for child in root:
                cur_date = date.strptime(child.get('Date'), '%d.%m.%Y')
                cur_value = round(float(child.find('VunitRate').text.replace(',', '.')), 2)

                # дополняем данные, так как обновляются они не каждый день
                if len(cur_data) > 0:
                    last_cur_data = cur_data[-1]
                    if last_cur_data.code == cur_code:
                        current_date = last_cur_data.date
                        while True:
                            current_date = current_date.__add__(timedelta(days=1))
                            if current_date >= cur_date:
                                break
                            cur_data.append(CurrencyDTO(code=cur_code, date=current_date, value=last_cur_data.value))
                
                cur_data.append(CurrencyDTO(code=cur_code, date=cur_date, value=cur_value))

    await update_currencies_db(cur_data)

            
async def get_currency_values(filter: CurrenciesFilterDTO):
    return await get_currency_values_db(filter)


async def get_actual_currency_value(code: str):
    return await get_actual_currency_value_db(code)