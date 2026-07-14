import logging

from app.workers.celery_app import celery

logger = logging.getLogger(__name__)


@celery.task(name="notifications.order_event", autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def send_order_notification(user_id: str, order_number: str, event: str) -> dict[str, str]:
    # Replace this adapter with SendGrid, SES, Firebase or a transactional SMS provider.
    logger.info("notification user=%s order=%s event=%s", user_id, order_number, event)
    return {"status": "queued", "order_number": order_number, "event": event}
