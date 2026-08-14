from django.shortcuts import render

from rest_framework import generics
from .models import Inventory
from .serializers import StoreInventorySerializer



class StoreInventoryListAPIView(generics.ListAPIView):
    serializer_class = StoreInventorySerializer

    def get_queryset(self):
        store_id = self.kwargs["store_id"]
        return (
            Inventory.objects.filter(store_id=store_id)
            .select_related("product", "product__category")
            .order_by("product__title")
        )