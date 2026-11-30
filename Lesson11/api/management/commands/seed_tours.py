from decimal import Decimal

from django.core.management.base import BaseCommand

from tours.models import Category, Tour

TOURS = [
    ("Конная прогулка по Ала-Арче", "35.00", ["конный"]),
    ("Закат у озера Иссык-Куль", "50.00", ["конный", "пеший"]),
    ("Поход к водопаду Аксуу", "25.00", ["пеший"]),
    ("Мотомаршрут по Боомскому ущелью", "80.00", ["мото"]),
    ("Горное плато Сон-Куль", "120.00", ["конный", "пеший"]),
    ("Мото-тур вокруг Иссык-Куля", "150.00", ["мото"]),
]


class Command(BaseCommand):
    help = "Создаёт категории и демонстрационные туры (повторный запуск ничего не дублирует)"

    def handle(self, *args, **options):
        categories = {
            name: Category.objects.get_or_create(name=name)[0]
            for name in ("конный", "пеший", "мото")
        }
        for title, price, names in TOURS:
            tour, _ = Tour.objects.get_or_create(
                title=title,
                defaults={"description": f"Демонстрационный тур: {title}", "price": Decimal(price)},
            )
            tour.categories.set([categories[n] for n in names])
        self.stdout.write(self.style.SUCCESS(f"Туров в базе: {Tour.objects.count()}"))
