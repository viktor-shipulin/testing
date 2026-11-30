import json
import urllib.error
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from django.urls import reverse

from api.handlers import json_server_error
from tours.models import Category, Tour

User = get_user_model()

URLOPEN = "api.services.urllib.request.urlopen"
PASSWORD = "Str0ngPass!2026"


def make_tours():
    """Создаёт 3 категории и 6 туров (по названию: Тур A ... Тур F)."""
    horse = Category.objects.create(name="конный")
    hike = Category.objects.create(name="пеший")
    moto = Category.objects.create(name="мото")
    data = [
        ("Тур A", "35.00", [horse]),
        ("Тур B", "50.00", [horse, hike]),
        ("Тур C", "25.00", [hike]),
        ("Тур D", "80.00", [moto]),
        ("Тур E", "120.00", [horse, hike]),
        ("Тур F", "150.00", [moto]),
    ]
    tours = []
    for title, price, categories in data:
        tour = Tour.objects.create(title=title, description="Описание", price=Decimal(price))
        tour.categories.set(categories)
        tours.append(tour)
    return tours


def fake_response(payload):
    """Подставляет ответ внешнего сервиса (контекстный менеджер с методом read)."""
    body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    mock = MagicMock()
    mock.__enter__.return_value.read.return_value = body
    return mock


class TourListTests(TestCase):
    """LIST: GET /api/tours/"""

    def setUp(self):
        self.tours = make_tours()
        self.url = reverse("api:tour_list")

    def test_list_returns_200_and_structure(self):
        """[Позитивный] Список отвечает 200 и содержит count, next, previous, results"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(set(data), {"count", "next", "previous", "results"})
        self.assertEqual(data["count"], 6)

    def test_list_paginates_five_per_page(self):
        """[Позитивный] На первой странице 5 туров, есть ссылка на следующую"""
        data = self.client.get(self.url).json()
        self.assertEqual(len(data["results"]), 5)
        self.assertIsNotNone(data["next"])
        self.assertIsNone(data["previous"])

    def test_second_page_has_remaining_tour(self):
        """[Позитивный] На второй странице остаётся один тур"""
        data = self.client.get(self.url, {"page": 2}).json()
        self.assertEqual(len(data["results"]), 1)
        self.assertEqual(data["results"][0]["title"], "Тур F")
        self.assertIsNone(data["next"])

    def test_item_has_expected_fields(self):
        """[Позитивный] Элемент списка содержит все поля тура"""
        item = self.client.get(self.url).json()["results"][0]
        self.assertEqual(
            set(item),
            {"id", "title", "description", "price", "categories", "created_at"},
        )

    def test_categories_are_names(self):
        """[Позитивный] Категории передаются списком названий"""
        item = self.client.get(self.url).json()["results"][0]
        self.assertEqual(item["categories"], ["конный"])

    def test_filter_by_category(self):
        """[Позитивный] Фильтр ?category= оставляет только туры этой категории"""
        data = self.client.get(self.url, {"category": "мото"}).json()
        self.assertEqual(data["count"], 2)
        self.assertEqual({t["title"] for t in data["results"]}, {"Тур D", "Тур F"})

    def test_filter_unknown_category_returns_empty(self):
        """[Позитивный] Неизвестная категория даёт пустой список, а не ошибку"""
        response = self.client.get(self.url, {"category": "лодки"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 0)
        self.assertEqual(response.json()["results"], [])

    def test_empty_database_returns_empty_list(self):
        """[Позитивный] Если туров нет, список пустой"""
        Tour.objects.all().delete()
        data = self.client.get(self.url).json()
        self.assertEqual(data["count"], 0)
        self.assertEqual(data["results"], [])

    def test_page_out_of_range_returns_404(self):
        """[Негативный] Страница за пределами списка даёт 404 в формате JSON"""
        response = self.client.get(self.url, {"page": 99})
        self.assertEqual(response.status_code, 404)
        body = response.json()
        self.assertEqual(body["status"], 404)
        self.assertIn("error", body)

    def test_invalid_page_returns_404(self):
        """[Негативный] Некорректный номер страницы даёт 404"""
        response = self.client.get(self.url, {"page": "abc"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["status"], 404)


class TourDetailTests(TestCase):
    """DETAIL: GET /api/tours/<id>/"""

    def setUp(self):
        self.tours = make_tours()
        self.tour = self.tours[1]  # Тур B: конный + пеший, 50.00
        self.url = reverse("api:tour_detail", args=[self.tour.pk])

    def test_detail_returns_tour(self):
        """[Позитивный] Деталь возвращает 200 и данные тура"""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["id"], self.tour.pk)
        self.assertEqual(data["title"], "Тур B")
        self.assertEqual(data["price"], "50.00")

    def test_detail_categories(self):
        """[Позитивный] В детали все категории тура"""
        data = self.client.get(self.url).json()
        self.assertEqual(sorted(data["categories"]), ["конный", "пеший"])

    def test_detail_missing_returns_404(self):
        """[Негативный] Несуществующий id даёт 404 в формате JSON"""
        response = self.client.get(reverse("api:tour_detail", args=[999]))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["status"], 404)

    def test_detail_non_numeric_id_returns_404(self):
        """[Негативный] Нечисловой id в адресе даёт 404 в формате JSON"""
        response = self.client.get("/api/tours/abc/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["status"], 404)

    def test_detail_delete_not_allowed(self):
        """[Негативный] Метод DELETE не разрешён: 405"""
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.json()["status"], 405)

    def test_detail_post_not_allowed(self):
        """[Негативный] Метод POST на деталь не разрешён: 405"""
        response = self.client.post(self.url, {})
        self.assertEqual(response.status_code, 405)


class TourCreateTests(TestCase):
    """Создание тура: POST /api/tours/ (только для вошедших пользователей)"""

    def setUp(self):
        self.url = reverse("api:tour_list")
        Category.objects.create(name="конный")
        User.objects.create_user("anna", "anna@example.com", PASSWORD)
        self.payload = {
            "title": "Новый тур",
            "description": "Описание",
            "price": "99.50",
            "categories": ["конный"],
        }

    def post_json(self, payload):
        return self.client.post(
            self.url, data=json.dumps(payload), content_type="application/json"
        )

    def login(self):
        self.client.login(username="anna", password=PASSWORD)

    def test_anonymous_cannot_create(self):
        """[Негативный] Анонимный пользователь не может создать тур: 403"""
        response = self.post_json(self.payload)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Tour.objects.count(), 0)

    def test_create_valid_tour(self):
        """[Позитивный] Корректные данные создают тур и возвращают 201"""
        self.login()
        response = self.post_json(self.payload)
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["title"], "Новый тур")
        self.assertEqual(data["categories"], ["конный"])
        self.assertEqual(Tour.objects.count(), 1)

    def test_empty_title_rejected(self):
        """[Негативный] Пустое название отклоняется: 400"""
        self.login()
        self.payload["title"] = ""
        response = self.post_json(self.payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("title", response.json()["details"])
        self.assertEqual(Tour.objects.count(), 0)

    def test_negative_price_rejected(self):
        """[Негативный] Отрицательная цена отклоняется: 400"""
        self.login()
        self.payload["price"] = "-5"
        response = self.post_json(self.payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("price", response.json()["details"])

    def test_zero_price_rejected(self):
        """[Негативный] Нулевая цена отклоняется: 400"""
        self.login()
        self.payload["price"] = "0"
        response = self.post_json(self.payload)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Tour.objects.count(), 0)

    def test_unknown_category_rejected(self):
        """[Негативный] Несуществующая категория отклоняется: 400"""
        self.login()
        self.payload["categories"] = ["лодки"]
        response = self.post_json(self.payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("categories", response.json()["details"])

    def test_empty_body_rejected(self):
        """[Негативный] Пустое тело запроса показывает ошибки обязательных полей: 400"""
        self.login()
        response = self.post_json({})
        self.assertEqual(response.status_code, 400)
        details = response.json()["details"]
        self.assertIn("title", details)
        self.assertIn("price", details)

    def test_non_numeric_price_rejected(self):
        """[Негативный] Нечисловая цена отклоняется: 400"""
        self.login()
        self.payload["price"] = "дорого"
        response = self.post_json(self.payload)
        self.assertEqual(response.status_code, 400)
        self.assertIn("price", response.json()["details"])

    def test_list_delete_not_allowed(self):
        """[Негативный] Метод DELETE на список не разрешён: 405"""
        self.login()
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, 405)


class TourPriceTests(TestCase):
    """Цена в валюте: GET /api/tours/<id>/price/ (курс берётся из внешнего сервиса)"""

    def setUp(self):
        self.tour = Tour.objects.create(title="Тур", price=Decimal("35.00"))
        self.url = reverse("api:tour_price", args=[self.tour.pk])

    def test_price_in_euro(self):
        """[Позитивный] Цена пересчитывается по курсу внешнего сервиса"""
        with patch(URLOPEN, return_value=fake_response({"rates": {"EUR": 0.5}})):
            response = self.client.get(self.url, {"currency": "EUR"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"tour": self.tour.pk, "currency": "EUR", "price": "17.50"},
        )

    def test_default_currency_is_eur(self):
        """[Позитивный] Без параметра currency используется EUR"""
        with patch(URLOPEN, return_value=fake_response({"rates": {"EUR": 0.5}})):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["currency"], "EUR")

    def test_currency_is_case_insensitive(self):
        """[Позитивный] Код валюты в нижнем регистре принимается"""
        with patch(URLOPEN, return_value=fake_response({"rates": {"EUR": 0.5}})):
            response = self.client.get(self.url, {"currency": "eur"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["currency"], "EUR")

    def test_price_rounding_half_up(self):
        """[Позитивный] Цена округляется до копеек в большую сторону (32.025 -> 32.03)"""
        with patch(URLOPEN, return_value=fake_response({"rates": {"EUR": 0.915}})):
            response = self.client.get(self.url, {"currency": "EUR"})
        self.assertEqual(response.json()["price"], "32.03")

    def test_unsupported_currency_rejected(self):
        """[Негативный] Неподдерживаемая валюта даёт 400, внешний сервис не вызывается"""
        with patch(URLOPEN) as urlopen:
            response = self.client.get(self.url, {"currency": "XYZ"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("currency", response.json()["details"])
        urlopen.assert_not_called()

    def test_missing_tour_returns_404(self):
        """[Негативный] Несуществующий тур даёт 404, внешний сервис не вызывается"""
        with patch(URLOPEN) as urlopen:
            response = self.client.get(reverse("api:tour_price", args=[999]))
        self.assertEqual(response.status_code, 404)
        urlopen.assert_not_called()

    def test_upstream_unavailable_returns_502(self):
        """[Негативный] Внешний сервис недоступен (ошибка сети): 502"""
        with patch(URLOPEN, side_effect=urllib.error.URLError("down")):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 502)

    def test_upstream_timeout_returns_502(self):
        """[Негативный] Внешний сервис не ответил вовремя (таймаут): 502"""
        with patch(URLOPEN, side_effect=TimeoutError("timed out")):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 502)

    def test_upstream_invalid_json_returns_502(self):
        """[Негативный] Внешний сервис вернул не JSON: 502"""
        with patch(URLOPEN, return_value=fake_response(b"<html>error</html>")):
            response = self.client.get(self.url)
        self.assertEqual(response.status_code, 502)

    def test_upstream_missing_rate_returns_502(self):
        """[Негативный] В ответе внешнего сервиса нет нужной валюты: 502"""
        with patch(URLOPEN, return_value=fake_response({"rates": {"USD": 1}})):
            response = self.client.get(self.url, {"currency": "EUR"})
        self.assertEqual(response.status_code, 502)

    def test_upstream_non_numeric_rate_returns_502(self):
        """[Негативный] Курс в ответе внешнего сервиса не число: 502"""
        with patch(URLOPEN, return_value=fake_response({"rates": {"EUR": "abc"}})):
            response = self.client.get(self.url, {"currency": "EUR"})
        self.assertEqual(response.status_code, 502)

    def test_502_error_format(self):
        """[Негативный] Ошибка 502 возвращается в едином JSON-формате"""
        with patch(URLOPEN, side_effect=urllib.error.URLError("down")):
            response = self.client.get(self.url)
        self.assertEqual(
            response.json(),
            {"error": "Внешний сервис курсов валют недоступен.", "status": 502},
        )

    def test_unexpected_error_returns_500(self):
        """[Негативный] Непредвиденная ошибка в коде даёт 500 в JSON и пишется в лог"""
        with patch("api.views.fetch_rate", side_effect=RuntimeError("boom")):
            with self.assertLogs("api.exceptions", level="ERROR"):
                response = self.client.get(self.url)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            response.json(),
            {"error": "Внутренняя ошибка сервера", "status": 500},
        )


class ErrorHandlerTests(TestCase):
    """Обработчики 404 и 500 вне DRF"""

    def test_unknown_api_path_returns_json_404(self):
        """[Негативный] Несуществующий адрес /api/... даёт 404 в формате JSON"""
        response = self.client.get("/api/unknown/")
        self.assertEqual(response.status_code, 404)
        self.assertIn("application/json", response["Content-Type"])
        self.assertEqual(
            response.json(),
            {"error": "Страница не найдена", "status": 404},
        )

    def test_unknown_site_path_keeps_html_404(self):
        """[Негативный] Несуществующий адрес вне /api/ даёт обычную страницу 404, а не JSON"""
        response = self.client.get("/no-such-page/")
        self.assertEqual(response.status_code, 404)
        self.assertNotIn("application/json", response["Content-Type"])

    def test_server_error_handler_returns_json_for_api(self):
        """[Негативный] Обработчик 500 для адресов /api/... отдаёт JSON"""
        request = RequestFactory().get("/api/anything/")
        response = json_server_error(request)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(
            json.loads(response.content),
            {"error": "Внутренняя ошибка сервера", "status": 500},
        )

    def test_server_error_handler_keeps_html_outside_api(self):
        """[Негативный] Обработчик 500 вне /api/ отдаёт обычную страницу, а не JSON"""
        request = RequestFactory().get("/crud/")
        response = json_server_error(request)
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("application/json", response["Content-Type"])
