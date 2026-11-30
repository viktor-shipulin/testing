from rest_framework import serializers

from tours.models import Category, Tour


class TourSerializer(serializers.ModelSerializer):
    """Тур для API. Категории передаются списком названий: ["конный", "пеший"]."""

    categories = serializers.SlugRelatedField(
        many=True,
        slug_field="name",
        queryset=Category.objects.all(),
    )

    class Meta:
        model = Tour
        fields = ["id", "title", "description", "price", "categories", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Цена должна быть больше нуля.")
        return value
