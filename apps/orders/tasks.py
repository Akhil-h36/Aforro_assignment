from celery import shared_task



@shared_task
def send_order_confirmation(order_id):
    from .models import Order



    try:
        order = Order.objects.select_related("store").get(id=order_id)
    except Order.DoesNotExist:
        return

    print(f"[order-confirmation] Order #{order.id} confirmed for store '{order.store.name}'.")