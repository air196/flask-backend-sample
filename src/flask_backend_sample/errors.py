from http import HTTPStatus
from typing import Any
from pydantic import BaseModel


class AppError(BaseModel):
    Status: int
    Title: str
    Detail: Any


class BaseAppException(Exception):
    status_code: HTTPStatus = HTTPStatus.INTERNAL_SERVER_ERROR

    def __init__(self, message: str, detail: Any = None):
        super().__init__(message)
        self.message = message
        self.detail = detail


class BadRequestException(BaseAppException):
    status_code = HTTPStatus.BAD_REQUEST


class EntityNotFoundException(BaseAppException):
    status_code = HTTPStatus.BAD_REQUEST


class IntegrationException(BaseAppException):
    status_code = HTTPStatus.INTERNAL_SERVER_ERROR