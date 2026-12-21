import itertools
import json
import os
import random
import uuid
from datetime import date, timedelta

from locust import HttpUser, between, task

DATA = json.load(open(os.environ.get("TOKENS_FILE", "loadtest/tokens.json")))
USERS = DATA["users"]
_next_user = itertools.count()


class Shopper(HttpUser):
    """Browse-heavy mix with a booking funnel. 409s are expected contention, not failures."""

    weight = 9
    wait_time = between(0.5, 2.0)

    def on_start(self):
        user = USERS[next(_next_user) % len(USERS)]
        self.auth = {"Authorization": f"Bearer {user['token']}"}
        self.bookings: list[str] = []
        self.known_slots: list[dict] = []
        r = self.client.get("/venues", params={"limit": 100}, name="GET /venues")
        self.venues = [v["id"] for v in r.json()["items"]] if r.ok else []

    @task(10)
    def browse(self):
        if not self.venues:
            return
        params = {
            "venue_id": random.choice(self.venues),
            "date": (date.today() + timedelta(days=random.randint(1, 6))).isoformat(),
            "limit": 20,
        }
        with self.client.get("/slots", params=params, name="GET /slots (search)", catch_response=True) as r:
            if r.status_code != 200:
                return r.failure(f"HTTP {r.status_code}")
            available = [i for i in r.json()["items"] if i["seats_left"] > 0]
            if available:
                self.known_slots = available
            r.success()

    @task(2)
    def slot_detail(self):
        if self.known_slots:
            slot_id = random.choice(self.known_slots)["slot_id"]
            self.client.get(f"/slots/{slot_id}", name="GET /slots/{id}")

    @task(3)
    def book(self):
        if not self.known_slots:
            return
        slot_id = random.choice(self.known_slots)["slot_id"]
        with self.client.post("/holds", json={"slot_id": slot_id}, headers=self.auth,
                              name="POST /holds", catch_response=True) as r:
            if r.status_code == 201:
                hold_id = r.json()["id"]
                r.success()
            elif r.status_code == 409:  # full or already holding
                return r.success()
            else:
                return r.failure(f"HTTP {r.status_code}: {r.text[:120]}")
        headers = {**self.auth, "Idempotency-Key": uuid.uuid4().hex}
        with self.client.post("/bookings", json={"hold_id": hold_id}, headers=headers,
                              name="POST /bookings", catch_response=True) as r:
            if r.status_code == 201:
                self.bookings.append(r.json()["id"])
                r.success()
            elif r.status_code == 409:
                r.success()
            else:
                r.failure(f"HTTP {r.status_code}: {r.text[:120]}")

    @task(1)
    def history(self):
        self.client.get("/bookings", params={"limit": 20}, headers=self.auth, name="GET /bookings")

    @task(1)
    def cancel(self):
        if self.bookings:
            booking_id = self.bookings.pop()
            self.client.post(f"/bookings/{booking_id}/cancel", headers=self.auth,
                             name="POST /bookings/{id}/cancel")


class LoginUser(HttpUser):
    """Exercises the argon2 path, which the token-based Shopper skips."""

    weight = 1
    wait_time = between(1, 3)

    @task
    def login(self):
        user = random.choice(USERS)
        self.client.post("/auth/login", json={"email": user["email"], "password": DATA["password"]},
                         name="POST /auth/login")
