from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver





from .models import Product, Category
from apps.search.cache import bump_search_cache_version


@receiver([post_save, post_delete], sender=Product)
def invalidate_on_product_change(sender, **kwargs):
    bump_search_cache_version()


@receiver([post_save, post_delete], sender=Category)
def invalidate_on_category_change(sender, **kwargs):
    bump_search_cache_version()