import inspect
import re
import unittest
from datetime import datetime
from pathlib import Path

from django.core.management.base import BaseCommand
from django.test.runner import DiscoverRunner
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg"}

CAPTIONS = {
    "01_list": "LIST: GET /api/tours/ — список туров (пагинация по 5)",
    "02_detail": "DETAIL: GET /api/tours/1/ — один тур",
    "03_error_404": "Ошибка 404: GET /api/tours/999/ — несуществующий тур",
    "04_list_page2": "LIST, вторая страница: GET /api/tours/?page=2",
}

ENDPOINTS = [
    ("GET", "/api/tours/", "LIST: список туров, пагинация по 5, фильтр ?category=", "200, 404"),
    ("GET", "/api/tours/<id>/", "DETAIL: один тур", "200, 404"),
    ("POST", "/api/tours/", "Создание тура (нужен вход)", "201, 400, 403"),
    ("GET", "/api/tours/<id>/price/?currency=EUR", "Цена в валюте, курс из внешнего сервиса", "200, 400, 404, 502"),
]

ERRORS = [
    ("400", "Некорректные данные (пустое название, цена <= 0, неизвестная категория или валюта)"),
    ("403", "Создание тура без входа в аккаунт"),
    ("404", "Нет тура с таким id, неверная страница списка, неизвестный адрес /api/..."),
    ("405", "Метод не разрешён (DELETE, POST на деталь и т.д.)"),
    ("500", "Непредвиденная ошибка сервера (пишется в лог)"),
    ("502", "Внешний сервис курсов недоступен, не ответил вовремя или вернул некорректный ответ"),
]


def iter_tests(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from iter_tests(item)
        else:
            yield item


def test_kind(description):
    if description.startswith("[Позитивный]"):
        return "Позитивный"
    if description.startswith("[Негативный]"):
        return "Негативный"
    return "Не указан"


def clean_description(description):
    return re.sub(r"^\[[^\]]+\]\s*", "", description)


def add_table(doc, header, rows):
    table = doc.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    for cell, text in zip(table.rows[0].cells, header):
        run = cell.paragraphs[0].add_run(text)
        run.bold = True
    for row in rows:
        cells = table.add_row().cells
        for cell, text in zip(cells, row):
            cell.text = str(text)
    return table


class Command(BaseCommand):
    help = "Запускает все тесты проекта и записывает отчёт (описание API, скриншоты, результаты тестов) в Word"

    def add_arguments(self, parser):
        parser.add_argument("--output", default="tests_report.docx")
        parser.add_argument("--screenshots", default="docs/screenshots")

    def handle(self, *args, **options):
        runner = DiscoverRunner(verbosity=0)
        runner.setup_test_environment()
        suite = runner.build_suite(None)
        tests = list(iter_tests(suite))

        old_config = runner.setup_databases()
        result = unittest.TestResult()
        suite.run(result)
        runner.teardown_databases(old_config)
        runner.teardown_test_environment()

        failed = {t.id(): tb for t, tb in result.failures}
        errored = {t.id(): tb for t, tb in result.errors}

        records = []
        for test in tests:
            test_id = test.id()
            method = getattr(type(test), test._testMethodName)
            description = (method.__doc__ or "").strip()
            if test_id in failed:
                status, traceback = "FAIL", failed[test_id]
            elif test_id in errored:
                status, traceback = "ERROR", errored[test_id]
            else:
                status, traceback = "OK", ""
            records.append({
                "id": test_id,
                "kind": test_kind(description),
                "description": clean_description(description),
                "status": status,
                "source": inspect.getsource(method),
                "traceback": traceback,
            })

        positive = sum(1 for r in records if r["kind"] == "Позитивный")
        negative = sum(1 for r in records if r["kind"] == "Негативный")
        unlabeled = len(records) - positive - negative
        passed = sum(1 for r in records if r["status"] == "OK")

        doc = Document()
        doc.add_heading("Документация API и отчёт по тестам", level=0)
        doc.add_paragraph(f"Дата формирования: {datetime.now():%d.%m.%Y %H:%M}")

        doc.add_heading("1. Сводка", level=1)
        add_table(doc, ["Показатель", "Значение"], [
            ("Всего тестов", len(records)),
            ("Успешно", passed),
            ("Провалено (FAIL)", len(failed)),
            ("Ошибок (ERROR)", len(errored)),
            ("Позитивных", positive),
            ("Негативных", negative),
            ("Без метки типа", unlabeled),
        ])

        doc.add_heading("2. Описание API", level=1)
        add_table(doc, ["Метод", "Адрес", "Назначение", "Коды ответа"], ENDPOINTS)

        doc.add_heading("3. Обработка ошибок", level=1)
        doc.add_paragraph(
            'Все ошибки API возвращаются в едином JSON-формате: {"error": "текст", "status": код}. '
            'Для 400 дополнительно передаётся поле "details" с ошибками по полям.'
        )
        add_table(doc, ["Код", "Когда возникает"], ERRORS)

        doc.add_heading("4. Скриншоты", level=1)
        screenshots_dir = Path(options["screenshots"])
        images = []
        if screenshots_dir.is_dir():
            images = sorted(p for p in screenshots_dir.iterdir() if p.suffix.lower() in IMAGE_EXTENSIONS)
        if not images:
            doc.add_paragraph(f"Скриншоты не найдены в папке {screenshots_dir}.")
        for path in images:
            doc.add_picture(str(path), width=Inches(6))
            caption = doc.add_paragraph(CAPTIONS.get(path.stem, path.stem))
            caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
            for run in caption.runs:
                run.italic = True

        doc.add_heading("5. Результаты тестов", level=1)
        add_table(
            doc,
            ["Тест", "Тип", "Статус"],
            [(r["id"], r["kind"], r["status"]) for r in records],
        )

        doc.add_heading("6. Подробности по каждому тесту", level=1)
        for r in records:
            doc.add_heading(r["id"], level=3)
            doc.add_paragraph(f"Тип: {r['kind']}. Статус: {r['status']}")
            if r["description"]:
                doc.add_paragraph(f"Описание: {r['description']}")
            code = doc.add_paragraph().add_run(r["source"])
            code.font.name = "Courier New"
            code.font.size = Pt(9)
            if r["traceback"]:
                doc.add_paragraph(r["traceback"])

        doc.save(options["output"])
        self.stdout.write(self.style.SUCCESS(
            f"Готово: {options['output']} (тестов: {len(records)}, скриншотов: {len(images)})"
        ))
