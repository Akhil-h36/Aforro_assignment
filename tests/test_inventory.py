from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory


class InventoryListingTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name="Electronics")
        self.store = Store.objects.create(name="Test Store", location="Test City")

        product_b = Product.objects.create(title="Banana Slicer", price=Decimal("199.00"), category=self.category)
        product_a = Product.objects.create(title="Aardvark Feeder", price=Decimal("299.00"), category=self.category)

        Inventory.objects.create(store=self.store, product=product_b, quantity=5)
        Inventory.objects.create(store=self.store, product=product_a, quantity=8)

    def test_inventory_listing_sorted_alphabetically_by_title(self):
        response = self.client.get(f"/stores/{self.store.id}/inventory/")
        self.assertEqual(response.status_code, 200)
        titles = [item["product_title"] for item in response.data["results"]]
        self.assertEqual(titles, sorted(titles))