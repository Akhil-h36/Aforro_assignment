from decimal import Decimal


from django.test import TestCase
from rest_framework.test import APIClient



from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory
from apps.orders.models import Order


class OrderCreationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name="Electronics")
        self.product = Product.objects.create(
            title="Test Mouse", price=Decimal("499.00"), category=self.category
        )
        self.store = Store.objects.create(name="Test Store", location="Test City")
        self.inventory = Inventory.objects.create(store=self.store, product=self.product, quantity=10)

    def test_order_confirmed_when_stock_sufficient(self):
        response = self.client.post(
            "/orders/",
            {"store_id": self.store.id, "items": [{"product_id": self.product.id, "quantity_requested": 3}]},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "CONFIRMED")

        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.quantity, 7)

    def test_order_rejected_when_stock_insufficient(self):
        response = self.client.post(
            "/orders/",
            {"store_id": self.store.id, "items": [{"product_id": self.product.id, "quantity_requested": 999}]},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "REJECTED")

        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.quantity, 10)  # stock must be untouched

    def test_store_order_listing_returns_only_that_store_orders(self):
        other_store = Store.objects.create(name="Other Store", location="Other City")
        Order.objects.create(store=self.store, status=Order.Status.CONFIRMED)
        Order.objects.create(store=other_store, status=Order.Status.CONFIRMED)

        response = self.client.get(f"/stores/{self.store.id}/orders/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
