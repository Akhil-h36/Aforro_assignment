
from rest_framework import serializers
from apps.products.models import Product


class ProductSearchSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name")
    store_quantity = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = Product
        fields = ["id", "title", "description", "price", "category_name", "created_at", "store_quantity"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.context.get("include_store_quantity"):
            self.fields.pop("store_quantity", None)
