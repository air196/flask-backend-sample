from http import HTTPStatus
from flask import make_response
from apiflask import APIFlask, HTTPError
from apiflask.types import ResponseHeaderType
from flask_limiter.errors import RateLimitExceeded
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.exc import StatementError
from werkzeug.exceptions import HTTPException
from .errors import AppError, BaseAppException, IntegrationException
import sentry_sdk


def _make_error_response(
    status_code: int | HTTPStatus,
    message: str,
    detail: object = None,
    headers: ResponseHeaderType | None = None,
):
    code = int(status_code)
    payload = AppError(
        Status=code,
        Title=message,
        Detail=detail,
    ).model_dump()

    response = make_response(payload, status_code)
    if headers:
        response.headers.extend(headers)
    return response


def register_error_handlers(app: APIFlask):
    
    @app.error_processor
    def process_error(error: HTTPError):
        payload = AppError(
            Status=error.status_code,
            Title=error.message,
            Detail=error.detail,
        ).model_dump()
        return payload, error.status_code, error.headers

    @app.errorhandler(IntegrationException)
    def handle_integration_error(ex: IntegrationException):
        sentry_sdk.capture_exception(ex)
        return _make_error_response(
            status_code=ex.status_code,
            message=ex.message,
            detail=ex.detail,
        )

    @app.errorhandler(BaseAppException)
    def handle_base_app_error(ex: BaseAppException):
        return _make_error_response(
            status_code=ex.status_code,
            message=ex.message,
            detail=ex.detail,
        )

    @app.errorhandler(RateLimitExceeded)
    def handle_rate_limit(ex: RateLimitExceeded):
        return _make_error_response(
            status_code=HTTPStatus.TOO_MANY_REQUESTS,
            message="Превышен лимит запросов. Пожалуйста, попробуйте позже",
        )

    @app.errorhandler(PydanticValidationError)
    def handle_pydantic_validation_error(ex: PydanticValidationError):
        return _make_error_response(
            status_code=HTTPStatus.UNPROCESSABLE_ENTITY,
            message="Ошибка валидации данных.",
            detail=ex.errors(include_url=False),
        )

    @app.errorhandler(StatementError)
    def handle_statement_error(ex: StatementError):
        return _make_error_response(
            status_code=HTTPStatus.BAD_REQUEST,
            message="Некорректные параметры запроса к базе данных",
            detail=str(ex.orig) if ex.orig else str(ex),
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(ex: HTTPException):
        return _make_error_response(
            status_code=ex.code or HTTPStatus.INTERNAL_SERVER_ERROR,
            message=ex.description or ex.name,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(ex: Exception):
        sentry_sdk.capture_exception(ex)
        return _make_error_response(
            status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
            message="Внутренняя ошибка сервера",
        )