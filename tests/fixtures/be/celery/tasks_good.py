from celery import shared_task
from django.db import transaction
from .models import Order


@shared_task(bind=True, acks_late=True, autoretry_for=(ConnectionError, TimeoutError), retry_backoff=True,
             retry_jitter=True, max_retries=8, soft_time_limit=30, time_limit=60)
def send_receipt(self, order_id: int):
    order = Order.objects.get(id=order_id)
    if order.receipt_sent_at:
        return
    mailer.send_receipt(order, idempotency_key=f"receipt:{order_id}")


def checkout(order_id):
    with transaction.atomic():
        Order.objects.filter(id=order_id).update(status="paid")
        transaction.on_commit(lambda: send_receipt.delay(order_id))
