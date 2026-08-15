from decimal import Decimal

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.products.models import Category, Product


class ProductSearchTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name="Electronics")
        Product.objects.create(title="Wireless Mouse", price=Decimal("499.00"), category=self.category)
        Product.objects.create(title="Wired Keyboard", price=Decimal("799.00"), category=self.category)
        Product.objects.create(title="Bluetooth Speaker", price=Decimal("1999.00"), category=self.category)

    def test_search_filters_by_keyword(self):
        response = self.client.get("/api/search/products/?q=mouse")
        self.assertEqual(response.status_code, 200)
        titles = [p["title"] for p in response.data["results"]]
        self.assertIn("Wireless Mouse", titles)
        self.assertNotIn("Bluetooth Speaker", titles)

    def test_search_filters_by_price_range(self):
        response = self.client.get("/api/search/products/?min_price=700&max_price=1000")
        self.assertEqual(response.status_code, 200)
        titles = [p["title"] for p in response.data["results"]]
        self.assertEqual(titles, ["Wired Keyboard"])


@override_settings(RATELIMIT_ENABLE=False)
class AutocompleteTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name="Electronics")
        Product.objects.create(title="Wireless Mouse", price=Decimal("499.00"), category=self.category)
        Product.objects.create(title="Wireless Keyboard", price=Decimal("799.00"), category=self.category)

    def test_autocomplete_requires_minimum_three_characters(self):
        response = self.client.get("/api/search/suggest/?q=wi")
        self.assertEqual(response.status_code, 400)

    def test_autocomplete_returns_suggestions(self):
        response = self.client.get("/api/search/suggest/?q=wire")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Wireless Mouse", response.data["suggestions"])
        self.assertIn("Wireless Keyboard", response.data["suggestions"])
