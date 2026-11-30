import json
import urllib.request

from django.conf import settings
from rest_framework.exceptions import APIException

SUPPORTED_CURRENCIES = {"USD", "EUR", "KGS", "RUB"}


class UpstreamError(APIException):
    """Внешний сервис недоступен или вернул некорректный ответ: 502 Bad Gateway."""

    status_code = 502
    default_detail = "Внешний сервис курсов валют недоступен."
    default_code = "bad_gateway"


def fetch_rate(currency):
    """Возвращает курс валюты к доллару. Любой сбой превращается в UpstreamError."""
    try:
        with urllib.request.urlopen(settings.EXCHANGE_API_URL, timeout=5) as response:
            payload = json.load(response)
        return float(payload["rates"][currency])
    except (OSError, ValueError, KeyError, TypeError):
        raise UpstreamError()
