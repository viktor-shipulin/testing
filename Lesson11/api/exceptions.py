import logging

from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def api_exception_handler(exc, context):
    """Приводит все ошибки API к единому JSON-формату."""
    response = exception_handler(exc, context)

    if response is None:
        # Необработанное исключение: пишем в лог и отдаём 500 в JSON.
        logger.exception("Unhandled API error", exc_info=exc)
        return Response(
            {"error": "Внутренняя ошибка сервера", "status": 500},
            status=500,
        )

    data = response.data
    if isinstance(data, dict) and "detail" in data:
        message = str(data["detail"])
    else:
        message = "Некорректные данные"

    response.data = {"error": message, "status": response.status_code}
    if response.status_code == 400:
        response.data["details"] = data
    return response
