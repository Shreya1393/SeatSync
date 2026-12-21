from datetime import timedelta

from app.services.holds import sweep_expired_holds
from tests.api_helpers import committed_users, insert_hold, scalar, seed_slot


def test_beat_schedule_and_task_registration():
    import app.worker.tasks  # noqa: F401  (registers the tasks)
    from app.worker.celery_app import celery_app

    scheduled = {entry["task"] for entry in celery_app.conf.beat_schedule.values()}
    assert scheduled == {"outbox.dispatch", "webhooks.redrive", "holds.expire_stale"}
    for name in ("notifications.send_booking_email", "webhooks.deliver", "outbox.dispatch",
                 "webhooks.redrive", "holds.expire_stale"):
        assert name in celery_app.tasks, name
    assert celery_app.conf.broker_url.endswith("/1")
    assert celery_app.conf.task_acks_late is True


async def test_hold_sweep_marks_expired_rows(session_factory, db_engine):
    (user,), _ = await committed_users(db_engine, 1)
    slot = await seed_slot(db_engine, capacity=2)
    hold_id = await insert_hold(db_engine, user.id, slot, ttl=timedelta(seconds=-5))
    assert await sweep_expired_holds(session_factory) >= 1
    assert await scalar(db_engine, "SELECT status FROM holds WHERE id = :i", i=hold_id) == "expired"
