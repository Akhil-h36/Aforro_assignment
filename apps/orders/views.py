from django.shortcuts import render


from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.products.models import Product
from apps.stores.models import Store, Inventory
from .models import Order, OrderItem
from .serializers import OrderCreateSerializer, OrderSerializer,OrderListSerializer
from .tasks import send_order_confirmation

from django.db.models import Sum
from rest_framework import generics

from drf_spectacular.utils import extend_schema





class OrderCreateAPIView(APIView):
    
    @extend_schema(request=OrderCreateSerializer, responses=OrderSerializer)
    def post(self,request):
        input_serializer = OrderCreateSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data

        store = get_object_or_404(Store, pk=data["store_id"])


        product_ids = [item["product_id"] for item in data["items"]]
        existing_products = Product.objects.filter(id__in=product_ids).values_list("id", flat=True)

        missing = set(product_ids) -set(existing_products)
        if missing:
            return Response({"detail": f"Unknown product_id(s): {sorted(missing)}"},status=status.HTTP_400_BAD_REQUEST,)


        with transaction.atomic():
            inventory_qs = Inventory.objects.select_for_update().filter(
                store=store, product_id__in=product_ids
            )
            inventory_by_product = {inv.product_id: inv for inv in inventory_qs}

            insufficient = any(
                inventory_by_product.get(item["product_id"]) is None
                or inventory_by_product[item["product_id"]].quantity < item["quantity_requested"]
                for item in data["items"]
            )

            order = Order.objects.create(
                store=store,
                status=Order.Status.REJECTED if insufficient else Order.Status.CONFIRMED,
            )
            OrderItem.objects.bulk_create(
                [
                    OrderItem(
                        order=order,
                        product_id=item["product_id"],
                        quantity_requested=item["quantity_requested"],
                    )
                    for item in data["items"]
                ]
            )


            if not insufficient:
                for item in data["items"]:
                    inv = inventory_by_product[item["product_id"]]
                    inv.quantity -= item["quantity_requested"]
                    inv.save(update_fields=["quantity"])

                transaction.on_commit(lambda oid=order.id: send_order_confirmation.delay(oid))

        output = OrderSerializer(order)
        return Response(output.data, status=status.HTTP_201_CREATED)

        




"""listing order detils"""

class StoreOrderListAPIView(generics.ListAPIView):
    serializer_class = OrderListSerializer

    def get_queryset(self):
        store_id = self.kwargs["store_id"]
        return (
            Order.objects.filter(store_id=store_id)
            .annotate(total_items=Sum("items__quantity_requested"))
            .order_by("-created_at")
        )