from typing import Optional
from datetime import date, timedelta

from sqlalchemy import MetaData, Column, Integer, Numeric, Unicode, Date, DateTime, Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, relationship as _relationship
from pydantic import BaseModel, Field, model_validator


metadata = MetaData()


class Base(DeclarativeBase):
    metadata = metadata


def relationship(*args, **kwargs):
    kwargs.setdefault('lazy', 'noload')
    return _relationship(*args, **kwargs)


class Pagination(BaseModel):
    page_num: int = Field(gt=0, default=1)
    page_size: int = Field(gt=0, le=50, default=10)


class PaginatedResult[T](BaseModel):
    data: list[T]
    total_count: int
    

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


class DepartmentsFIlterDTO(BaseModel):
    search_by_name: Optional[str] = Field(default=None)
    pagination: Optional[Pagination] = Field(default=None)



class EntitiesToRemoveDTO(BaseModel):
    ids: list[int] = Field(min_length=1)



class Employee(Base):
    __tablename__ = 'Сотрудник'

    id = Column(Integer, name='Ключ', primary_key=True)
    fio = Column(Unicode(255), name='ФИО', nullable=False)
    birth_date = Column(Date, name='ДатаРождения', nullable=False)
    hire_date = Column(Date, name='ДатаПриема', nullable=False)
    department_id = Column(Integer, ForeignKey('Отдел.Ключ', name='сотрудник_отдел_fk', onupdate='RESTRICT', ondelete='RESTRICT', deferrable=False), name='КлючОтдела', nullable=False)

    department = relationship(Department, foreign_keys=[department_id], uselist=False, viewonly=True)


class EmployeeToAddDTO(BaseModel):
    fio: str = Field(min_length=1)
    birth_date: date = Field(le=date.today())
    department_id: int


class EmployeeDTO(OutputDTO):
    id: int
    fio: str
    birth_date: date
    hire_date: date

    department: Optional[DepartmentDTO] = None


class EmployeesFIlterDTO(BaseModel):
    search_by_fio: Optional[str] = Field(default=None)
    birth_date_from: Optional[date] = Field(default=None)
    birth_date_to: Optional[date] = Field(default=None)
    hire_date_from: Optional[date] = Field(default=None)
    hire_date_to: Optional[date] = Field(default=None)
    pagination: Pagination

    @model_validator(mode='after')
    def validate_dates(self: EmployeesFIlterDTO):
        if self.birth_date_from and self.birth_date_to and self.birth_date_from > self.birth_date_to \
        or self.hire_date_from and self.hire_date_to and self.hire_date_from > self.hire_date_to:
            raise ValueError('Дата начала не может превышать дату окончания') # ValidationError.from_exception_data(...)
        return self



class Currency(Base):
    __tablename__ = 'КурсВалюты'

    id = Column(Integer, name='Ключ', primary_key=True)
    code = Column(Unicode(255), name='Код', nullable=False)
    value = Column(Numeric(12,2), name='Курс', nullable=False)
    date = Column(Date, name='Дата', nullable=False)
    updated_at = Column(DateTime, name='ДатаОбновления', nullable=False)

    __table_args__ = (
        UniqueConstraint('Код', 'Дата', name='курс_валюты_uk'),
    )


class CurrencyDTO(OutputDTO):
    code: str
    value: float
    date: date


class CurrenciesFilterDTO(BaseModel):
    code: str
    date_from: date = Field(le=date.today(), default=date.today().__add__(timedelta(days=-7)))
    date_to: date = Field(le=date.today(), default=date.today())

    @model_validator(mode='after')
    def validate_dates(self: CurrenciesFilterDTO):
        if self.date_from > self.date_to:
            raise ValueError('Дата начала не может превышать дату окончания') # ValidationError.from_exception_data(...)
        return self


class CurrenciesResultDTO(OutputDTO):
    results: list[CurrencyDTO]