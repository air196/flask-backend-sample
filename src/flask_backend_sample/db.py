from datetime import datetime, date, timedelta

import sqlalchemy as sa
from sqlalchemy import event, select, insert, update, delete, func
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker as AsyncSessionMaker
from sqlalchemy.orm import joinedload

from sqlalchemy.dialects.sqlite.aiosqlite import AsyncAdapt_aiosqlite_connection as SQLiteConnection

from .models import (
    PaginatedResult, EntitiesToRemoveDTO, 
    DepartmentToAddDTO, Department, DepartmentDTO, DepartmentsFilterDTO, 
    EmployeeToAddDTO, Employee, EmployeeDTO, EmployeesFilterDTO, EmployeesExportFilterDTO,
    Currency, CurrencyDTO, CurrenciesFilterDTO, CurrenciesResultDTO
)

from .errors import BadRequestException, EntityNotFoundException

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
        departments_count = await session.scalar(select(func.count()).select_from(Department).where(func.lower(Department.name) == department.name.lower()))
        if departments_count > 0:
            raise BadRequestException('Отдел с таким именем уже существует')
        added_department = await session.scalar(
            insert(Department)
            .values(name=department.name)
            .returning(Department)
        )
        return DepartmentDTO.model_validate(added_department)
    

async def get_departments(filter: DepartmentsFilterDTO):
    async with sessionmaker.begin() as session:
        query = select(Department).where(
            filter.searchByName == None or func.lower(Department.name).contains(filter.searchByName.lower())
        ).order_by(Department.name).options(joinedload(Department.employees))
        count = await session.scalar(
            select(func.count()).select_from(query.subquery())
        )
        if filter.pagination:
            query = query.limit(filter.pagination.pageSize).offset(filter.pagination.pageSize*(filter.pagination.pageNumber-1))
        departments = await session.scalars(query)
        return PaginatedResult[DepartmentDTO](
            data=[DepartmentDTO.model_validate(department) for department in departments.unique()],
            totalCount=count
        )


async def remove_departments(departments: EntitiesToRemoveDTO):
    async with sessionmaker.begin() as session:
        employees_count = await session.scalar(select(func.count()).select_from(Employee).where(Employee.departmentId.in_(departments.ids)))
        if employees_count > 0:
            raise BadRequestException('В некоторых отделах есть сотрудники')
        removed_rows = (await session.execute(delete(Department).where(Department.id.in_(departments.ids)))).rowcount
        if removed_rows != len(set(departments.ids)):
            raise EntityNotFoundException('Некоторые из указанных отделов не найдены')


    
async def add_employee(employee: EmployeeToAddDTO):
    async with sessionmaker.begin() as session:
        department = await session.scalar(select(Department).where(Department.id==employee.departmentId))
        if not department:
            raise EntityNotFoundException('Отдел указан неверно')
        added_employee = await session.scalar(
            insert(Employee)
            .values(fio=employee.fio,
                    departmentId=employee.departmentId,
                    birthDate=employee.birthDate,
                    hireDate=func.current_date(),
                    salary=employee.salary
                    ).returning(Employee)
        )
        return EmployeeDTO.model_validate(added_employee)
    

def __get_employees_query__(filter: EmployeesFilterDTO | EmployeesExportFilterDTO):
    return select(Employee).where(sa.and_(
            not filter.searchByFio or func.lower(Employee.fio).contains(filter.searchByFio.lower()),
            not filter.birthDate or not filter.birthDate.start or Employee.birthDate >= filter.birthDate.start,
            not filter.birthDate or not filter.birthDate.end or Employee.birthDate <= filter.birthDate.end,
            not filter.hireDate or not filter.hireDate.start or Employee.hireDate >= filter.hireDate.start,
            not filter.hireDate or not filter.hireDate.end or Employee.hireDate <= filter.hireDate.end,
            not filter.departments or len(filter.departments) == 0 or Employee.departmentId.in_(filter.departments),
        )).order_by(Employee.fio, Employee.birthDate, Employee.hireDate, Employee.id).options(joinedload(Employee.department))


async def get_employees(filter: EmployeesFilterDTO):
    async with sessionmaker.begin() as session:
        query = __get_employees_query__(filter)
        count = await session.scalar(
            select(func.count()).select_from(query.subquery())
        )
        employees = await session.scalars(
            query.limit(filter.pagination.pageSize).offset(filter.pagination.pageSize*(filter.pagination.pageNumber-1))
        )
        return PaginatedResult[EmployeeDTO](
            data=[EmployeeDTO.model_validate(employee) for employee in employees.unique()],
            totalCount=count
        )


async def get_employees_export_data(filter: EmployeesExportFilterDTO):
    async with sessionmaker.begin() as session:
        query = __get_employees_query__(filter)
        employees = await session.scalars(query)
        return [EmployeeDTO.model_validate(employee) for employee in employees.unique()]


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
                .values(value=cur.value, updatedAt=updated_at)
            )).rowcount
            if updated_rows == 0:
                await session.execute(
                    insert(Currency)
                    .values(code=cur.code, date=cur.date, value=cur.value, updatedAt=updated_at)
                )

            
async def get_currency_values(filter: CurrenciesFilterDTO):
    async with sessionmaker.begin() as session:
        currencies = await session.scalars(
            select(Currency)
            .where(sa.and_(
                func.upper(Currency.code)==filter.code.upper(),
                Currency.date>=filter.dateFrom,
                Currency.date<=filter.dateTo))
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