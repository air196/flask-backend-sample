import config

from datetime import date, datetime, timedelta

import httpx
import xml.etree.ElementTree as xmlEtree

from collections.abc import Callable, Iterable, Sequence
from typing import Any

from contextlib import closing
from io import BytesIO
from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from .errors import IntegrationException

from .models import EntitiesToRemoveDTO, DepartmentToAddDTO, DepartmentsFilterDTO, EmployeeToAddDTO, EmployeesFilterDTO, EmployeesExportFilterDTO, CurrencyDTO, CurrenciesFilterDTO
from .db import (
    add_department as add_department_db, get_departments as get_departments_db, remove_departments as remove_departments_db,
    add_employee as add_employee_db, get_employees as get_employees_db, get_employees_export_data as get_employees_export_data_db, remove_employees as remove_employees_db,
    update_currencies as update_currencies_db, get_currency_values as get_currency_values_db, get_actual_currency_value as get_actual_currency_value_db
)



async def add_department(department: DepartmentToAddDTO):
    return await add_department_db(department)


async def get_departments(filter: DepartmentsFilterDTO):
    return await get_departments_db(filter)


async def remove_departments(departments: EntitiesToRemoveDTO):
    return await remove_departments_db(departments)


async def add_employee(employee: EmployeeToAddDTO):
    return await add_employee_db(employee)


async def get_employees(filter: EmployeesFilterDTO):
    return await get_employees_db(filter)


def _write_table[T](
    ws: Worksheet,
    items: Iterable[T],
    headers: Sequence[str],
    extractors: Sequence[Callable[[T], Any]],
    *,
    columns_width: int | Sequence[int | None] | None = None,
    freeze_header: bool = False,
    freeze_columns: int = 0,
    date_format: str = r'dd\.mm\.yyyy',
    datetime_format: str = r'dd\.mm\.yyyy hh:mm',
):
    if len(headers) != len(extractors):
        raise ValueError('Количество заголовков должно совпадать с количеством элементов')

    if not (0 <= freeze_columns <= len(headers)):
        raise ValueError('freeze_columns не может быть меньше 0 или больше количества столбцов')

    if columns_width is not None:
        if isinstance(columns_width, int) and not isinstance(columns_width, bool):
            for idx in range(1, len(headers) + 1):
                col_letter = get_column_letter(idx)
                ws.column_dimensions[col_letter].width = columns_width
        elif isinstance(columns_width, Sequence) and not isinstance(columns_width, (str, bytes)):
            if len(columns_width) != len(headers):
                raise ValueError('Длина columns_width должна совпадать с количеством заголовков')
            for idx, width in enumerate(columns_width, start=1):
                if width is not None:
                    col_letter = get_column_letter(idx)
                    ws.column_dimensions[col_letter].width = width
        else:
            raise TypeError('columns_width задан некорректно')

    if freeze_header or freeze_columns > 0:
        freeze_col_letter = get_column_letter(freeze_columns + 1)
        freeze_row_idx = 2 if freeze_header else 1
        ws.freeze_panes = f'{freeze_col_letter}{freeze_row_idx}'

    header_font = Font(bold=True, color='FFFFFF')
    header_fill = PatternFill(start_color='4F81BD', end_color='4F81BD', fill_type='solid')
    header_align = Alignment(horizontal='center', vertical='center')

    thin_side = Side(border_style='thin', color='D9D9D9')
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    header_cells = []
    for title in headers:
        cell = WriteOnlyCell(ws, value=title)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align
        header_cells.append(cell)
    ws.append(header_cells)

    for item in items:
        row_cells = []
        for get_value in extractors:
            val = get_value(item)
            cell = WriteOnlyCell(ws, value=val)
            cell.border = cell_border
            if isinstance(val, datetime):
                cell.number_format = datetime_format
            elif isinstance(val, date):
                cell.number_format = date_format
            row_cells.append(cell)
        ws.append(row_cells)


async def export_employees(filter: EmployeesExportFilterDTO):
    employees = await get_employees_export_data_db(filter)
    buffer = BytesIO()
    with closing(Workbook(write_only=True)) as wb:
        ws = wb.create_sheet(title='Сотрудники')
        headers = ['ФИО', 'Дата рождения', 'Дата приема', 'Отдел', 'Зарплата']
        _write_table(
            ws=ws,
            items=employees,
            headers=headers,
            extractors=[
                lambda emp: emp.fio,
                lambda emp: emp.birthDate,
                lambda emp: emp.hireDate,
                lambda emp: emp.department.name,
                lambda emp: emp.salary
            ],
            freeze_header=True,
            freeze_columns=1,
            columns_width=[40, 16, 16, 50, 14]
        )
        wb.save(buffer)

    buffer.seek(0)
    return buffer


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