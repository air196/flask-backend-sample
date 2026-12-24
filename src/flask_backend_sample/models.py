from typing import Optional
from datetime import date, timedelta

import sqlalchemy as sa
from sqlalchemy import MetaData, Column, Integer, Numeric, Unicode, Date, DateTime, Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, relationship as _relationship
from pydantic import BaseModel, Field, model_validator, computed_field


metadata = MetaData()


class Base(DeclarativeBase):
    metadata = metadata


def relationship(*args, **kwargs):
    kwargs.setdefault('lazy', 'noload')
    return _relationship(*args, **kwargs)


class Pagination(BaseModel):
    pageNumber: int = Field(gt=0, default=1)
    pageSize: int = Field(gt=0, le=50, default=10)


class PaginatedResult[T](BaseModel):
    data: list[T]
    totalCount: int
    

class OptionalDatesRangeDTO(BaseModel):
    start: Optional[date] = Field(default=None)
    end: Optional[date] = Field(default=None)

    @model_validator(mode='after')
    def validate_dates(self: OptionalDatesRangeDTO):
        if not self.start and not self.end:
            raise ValueError('Необходимо указать дату начала или дату окончания') # ValidationError.from_exception_data(...)
        if self.start and self.end and self.start > self.end:
            raise ValueError('Дата начала не может превышать дату окончания') # ValidationError.from_exception_data(...)
        return self
    

class OutputDTO(BaseModel):
    model_config = { 'from_attributes': True }



class Department(Base):
    __tablename__ = 'Отдел'

    id = Column(Integer, name='Ключ', primary_key=True)
    name = Column(Unicode(255), name='Наименование', nullable=False, unique=True)

    employees = relationship('Employee')


class DepartmentToAddDTO(BaseModel):
    name: str = Field(min_length=1)


class DepartmentDTO(OutputDTO):
    id: int
    name: str

    employees: list['EmployeeDTO'] = Field(default=[])

    @computed_field
    @property
    def averageSalary(self) -> Optional[int]:
        if not self.employees:
            return None
        if len(self.employees) == 0:
            return 0
        return int(sum(emp.salary for emp in self.employees) / len(self.employees))


class DepartmentsFilterDTO(BaseModel):
    searchByName: Optional[str] = Field(default=None)
    pagination: Optional[Pagination] = Field(default=None)



class EntitiesToRemoveDTO(BaseModel):
    ids: list[int] = Field(min_length=1)



class Employee(Base):
    __tablename__ = 'Сотрудник'

    id = Column(Integer, name='Ключ', primary_key=True)
    fio = Column(Unicode(255), name='ФИО', nullable=False)
    birthDate = Column(Date, name='ДатаРождения', nullable=False)
    hireDate = Column(Date, name='ДатаПриема', nullable=False)
    salary = Column(Integer, name='Зарплата', nullable=False, server_default=sa.text('0'))
    departmentId = Column(Integer, ForeignKey('Отдел.Ключ', name='сотрудник_отдел_fk', onupdate='RESTRICT', ondelete='RESTRICT', deferrable=False), name='КлючОтдела', nullable=False)

    department = relationship(Department, foreign_keys=[departmentId], uselist=False, viewonly=True)


class EmployeeToAddDTO(BaseModel):
    fio: str = Field(min_length=1)
    birthDate: date = Field(le=date.today())
    salary: int = Field(gt=0, le=10_000_000, default=50_000)
    departmentId: int


class EmployeeDTO(OutputDTO):
    id: int
    fio: str
    birthDate: date
    hireDate: date
    salary: int

    department: Optional[DepartmentDTO] = Field(default=None)


class EmployeesExportFilterDTO(BaseModel):
    searchByFio: Optional[str] = Field(default=None)
    birthDate: Optional[OptionalDatesRangeDTO] = Field(default=None)
    hireDate: Optional[OptionalDatesRangeDTO] = Field(default=None)
    departments: Optional[list[int]] = Field(default=None)


class EmployeesFilterDTO(EmployeesExportFilterDTO):
    pagination: Pagination



class Currency(Base):
    __tablename__ = 'КурсВалюты'

    id = Column(Integer, name='Ключ', primary_key=True)
    code = Column(Unicode(255), name='Код', nullable=False)
    value = Column(Numeric(12,2), name='Курс', nullable=False)
    date = Column(Date, name='Дата', nullable=False)
    updatedAt = Column(DateTime, name='ДатаОбновления', nullable=False)

    __table_args__ = (
        UniqueConstraint('Код', 'Дата', name='курс_валюты_uk'),
    )


class CurrencyDTO(OutputDTO):
    code: str
    value: float
    date: date


class CurrenciesFilterDTO(BaseModel):
    code: str
    dateFrom: date = Field(le=date.today(), default=date.today().__add__(timedelta(days=-7)))
    dateTo: date = Field(le=date.today(), default=date.today())

    @model_validator(mode='after')
    def validate_dates(self: CurrenciesFilterDTO):
        if self.dateFrom > self.dateTo:
            raise ValueError('Дата начала не может превышать дату окончания') # ValidationError.from_exception_data(...)
        return self


class CurrenciesResultDTO(OutputDTO):
    results: list[CurrencyDTO]