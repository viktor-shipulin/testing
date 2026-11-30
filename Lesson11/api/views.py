from decimal import ROUND_HALF_UP, Decimal

from django.shortcuts import get_object_or_404
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from tours.models import Tour

from .serializers import TourSerializer
from .services import SUPPORTED_CURRENCIES, fetch_rate


class TourListCreateView(generics.ListCreateAPIView):
    """LIST: список туров (с пагинацией и фильтром ?category=). POST: создание тура (нужен вход)."""

    serializer_class = TourSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        queryset = Tour.objects.prefetch_related("categories")
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(categories__name=category)
        return queryset


class TourDetailView(generics.RetrieveAPIView):
    """DETAIL: один тур по id."""

    queryset = Tour.objects.prefetch_related("categories")
    serializer_class = TourSerializer


class TourPriceView(APIView):
    """Цена тура в выбранной валюте. Курс берётся из внешнего сервиса (его сбой даёт 502)."""

    def get(self, request, pk):
        tour = get_object_or_404(Tour, pk=pk)
        currency = request.query_params.get("currency", "EUR").upper()
        if currency not in SUPPORTED_CURRENCIES:
            raise ValidationError(
                {"currency": f"Поддерживаются: {', '.join(sorted(SUPPORTED_CURRENCIES))}"}
            )
        rate = Decimal(str(fetch_rate(currency)))
        price = (tour.price * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return Response({"tour": tour.pk, "currency": currency, "price": str(price)})
