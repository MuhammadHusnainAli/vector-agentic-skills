import time
from celery import shared_task
from django.db import transaction
from .models import Order


@shared_task(bind=True, max_retries=None)
def charge_order(self, order: Order):
    try:
        order.charge()
    except ConnectionError as exc:
        raise self.retry(exc=exc)


@shared_task(autoretry_for=(Exception,))
def send_receipt(order_id: int):
    time.sleep(5)
    report = build_report.delay(order_id).get()
    return report


@shared_task
def build_report(order_id):
    return order_id


def checkout(order_id):
    with transaction.atomic():
        Order.objects.filter(id=order_id).update(status="paid")
        send_receipt.delay(order_id)
