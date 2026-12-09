from datetime import datetime, date, timedelta

import sqlalchemy as sa
from sqlalchemy import event, select, insert, update, delete, func
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker as AsyncSessionMaker
from sqlalchemy.orm import joinedload

from sqlalchemy.dialects.sqlite.aiosqlite import AsyncAdapt_aiosqlite_connection as SQLiteConnection

from .models import PaginatedResult, EntitiesToRemoveDTO, DepartmentToAddDTO, Department, DepartmentDTO, DepartmentsFIlterDTO, EmployeeToAddDTO, Employee, EmployeeDTO, EmployeesFIlterDTO, Currency, CurrencyDTO, CurrenciesFilterDTO, CurrenciesResultDTO

from .errors import BadRequestException

from config import DB_CONNECTION_STRING


engine = create_async_engine(DB_CONNECTION_STRING)

@event.listens_for(engine.sync_engine, 'connect')
def __set_sqlite_pragma__(dbapi_connection, connection_record):
    if not isinstance(dbapi_connection, SQLiteConnection):
        return
        
    dbapi_connection.create_function('lower', 1, lambda s: s.lower() if s else None)
    dbapi_connection.create_function('upper', 1, lambda s: s.upper() if s else None)

    cursor = dbapi_connection.cursor()
    cursor.execute('PRAGMA foreign_keys=ON;')
    cursor.close()

sessionmaker = AsyncSessionMaker(engine, expire_on_commit=False)


async def add_department(department: DepartmentToAddDTO):
    async with sessionmaker.begin() as session:
        added_department = await session.scalar(
            insert(Department)
            .values(name=department.name)
            .returning(Department)
        )
        return DepartmentDTO.model_validate(added_department)
    

async def get_departments(filter: DepartmentsFIlterDTO):
    async with sessionmaker.begin() as session:
        query = select(Department).where(
            filter.search_by_name == None or func.lower(Department.name).contains(filter.search_by_name.lower())
        ).order_by(Department.name).options(joinedload(Department.employees))
        count = await session.scalar(
            select(func.count()).select_from(query.subquery())
        )
        if filter.pagination:
            query = query.limit(filter.pagination.page_size).offset(filter.pagination.page_size*(filter.pagination.page_num-1))
        departments = await session.scalars(query)
        return PaginatedResult[DepartmentDTO](
            data=[DepartmentDTO.model_validate(department) for department in departments.unique()],
            total_count=count
        )


async def remove_departments(departments: EntitiesToRemoveDTO):
    async with sessionmaker.begin() as session:
        removed_rows = (await session.execute(delete(Department).where(Department.id.in_(departments.ids)))).rowcount
        if removed_rows != len(set(departments.ids)):
            raise BadRequestException('Некоторые из указанных отделов не найдены')


    
async def add_employee(employee: EmployeeToAddDTO):
    async with sessionmaker.begin() as session:
        added_employee = await session.scalar(
            insert(Employee)
            .values(fio=employee.fio,
                    department_id=employee.department_id,
                    birth_date=employee.birth_date,
                    hire_date=func.current_date()
                    ).returning(Employee)
        )
        return EmployeeDTO.model_validate(added_employee)
    

async def get_employees(filter: EmployeesFIlterDTO):
    async with sessionmaker.begin() as session:
        query = select(Employee).where(sa.and_(
            not filter.search_by_fio or func.lower(Employee.fio).contains(filter.search_by_fio.lower()),
            not filter.birth_date or not filter.birth_date.start or Employee.birth_date >= filter.birth_date.start,
            not filter.birth_date or not filter.birth_date.end or Employee.birth_date <= filter.birth_date.end,
            not filter.hire_date or not filter.hire_date.start or Employee.hire_date >= filter.hire_date.start,
            not filter.hire_date or not filter.hire_date.end or Employee.hire_date <= filter.hire_date.end,
        )).order_by(Employee.fio, Employee.birth_date, Employee.hire_date, Employee.id).options(joinedload(Employee.department))
        count = await session.scalar(
            select(func.count()).select_from(query.subquery())
        )
        employees = await session.scalars(query.limit(filter.pagination.page_size).offset(filter.pagination.page_size*(filter.pagination.page_num-1))
        )
        return PaginatedResult[EmployeeDTO](
            data=[EmployeeDTO.model_validate(employee) for employee in employees.unique()],
            total_count=count
        )


async def remove_employees(employees: EntitiesToRemoveDTO):
    async with sessionmaker.begin() as session:
        removed_rows = (await session.execute(
            delete(Employee)
            .where(Employee.id.in_(employees.ids))
        )).rowcount
        if removed_rows != len(set(employees.ids)):
            raise BadRequestException('Некоторые из указанных сотрудников не найдены')



async def update_currencies(currencies: list[CurrencyDTO]):
    updated_at = datetime.now()
    async with sessionmaker.begin() as session:
        for cur in currencies:
            updated_rows = (await session.execute(
                update(Currency)
                .where(sa.and_(Currency.code==cur.code, Currency.date==cur.date))
                .values(value=cur.value, updated_at=updated_at)
            )).rowcount
            if updated_rows == 0:
                await session.execute(
                    insert(Currency)
                    .values(code=cur.code, date=cur.date, value=cur.value, updated_at=updated_at)
                )

            
async def get_currency_values(filter: CurrenciesFilterDTO):
    async with sessionmaker.begin() as session:
        currencies = await session.scalars(
            select(Currency)
            .where(sa.and_(
                func.upper(Currency.code)==filter.code.upper(),
                Currency.date>=filter.date_from,
                Currency.date<=filter.date_to))
            .order_by(Currency.code, Currency.date)
        )
        return CurrenciesResultDTO(results=[CurrencyDTO.model_validate(cur) for cur in currencies])


async def get_actual_currency_value(code: str):
    tomorrow = date.today().__add__(timedelta(days=1))
    async with sessionmaker.begin() as session:
        curr = await session.scalar(
            select(Currency)
            .where(sa.and_(Currency.code==code, Currency.date<=tomorrow))
            .order_by(Currency.date.desc())
        )
        return CurrencyDTO.model_validate(curr)