import random 
from django.core.management.base import BaseCommand
from django.db import transaction


from faker import Faker

from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory


fake = Faker()

CATEGORY_NAMES = [
    "Electronics", "Groceries", "Home & Kitchen", "Fashion", "Sports",
    "Books", "Toys", "Beauty", "Automotive", "Furniture", "Stationery", "Footwear",
]


class Command(BaseCommand):
    help = "Seed the database with categories, products, stores, and inventory."

    def add_arguments(self, parser):
        parser.add_argument("--products", type=int, default=1200)
        parser.add_argument("--stores", type=int, default=25)
        parser.add_argument("--inventory-per-store", type=int, default=350)

    def handle(self, *args, **options):
        num_products = options["products"]
        num_stores = options["stores"]
        inventory_per_store = options["inventory_per_store"]

        self.stdout.write("Seeding categories...")
        categories = [Category.objects.get_or_create(name=name)[0] for name in CATEGORY_NAMES]

        self.stdout.write(f"Seeding {num_products} products...")
        existing = Product.objects.count()
        to_create = max(0, num_products - existing)
        batch = []
        for _ in range(to_create):
            batch.append(
                Product(
                    title=fake.unique.catch_phrase(),
                    description=fake.sentence(nb_words=12),
                    price=round(random.uniform(50, 25000), 2),
                    category=random.choice(categories),
                )
            )
            if len(batch) >= 500:
                Product.objects.bulk_create(batch)
                batch = []
        if batch:
            Product.objects.bulk_create(batch)
        fake.unique.clear()

        self.stdout.write(f"Seeding {num_stores} stores...")
        existing_stores = Store.objects.count()
        stores = list(Store.objects.all())
        for _ in range(max(0, num_stores - existing_stores)):
            store = Store.objects.create(name=f"{fake.city()} Store", location=fake.address())
            stores.append(store)

        all_product_ids = list(Product.objects.values_list("id", flat=True))

        self.stdout.write("Seeding inventory...")
        for store in stores:
            already_stocked = set(
                Inventory.objects.filter(store=store).values_list("product_id", flat=True)
            )
            available_ids = [pid for pid in all_product_ids if pid not in already_stocked]
            needed = max(0, inventory_per_store - len(already_stocked))
            chosen = random.sample(available_ids, min(needed, len(available_ids)))

            inv_batch = [
                Inventory(store=store, product_id=pid, quantity=random.randint(0, 200))
                for pid in chosen
            ]
            Inventory.objects.bulk_create(inv_batch)

        self.stdout.write(self.style.SUCCESS(
            f"Done. Categories={Category.objects.count()} "
            f"Products={Product.objects.count()} Stores={Store.objects.count()} "
            f"Inventory rows={Inventory.objects.count()}"
        ))
        




