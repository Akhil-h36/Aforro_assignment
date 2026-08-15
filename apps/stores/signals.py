from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

from .models import Inventory
from apps.search.cache import bump_search_cache_version


@receiver([post_save, post_delete], sender=Inventory)
def invalidate_on_inventory_change(sender, **kwargs):
    bump_search_cache_version()




    