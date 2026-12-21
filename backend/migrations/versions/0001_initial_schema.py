"""initial schema

Revision ID: 0001
Revises:
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TS = """created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()"""

TABLES_WITH_UPDATED_AT = [
    "users", "venues", "rooms", "slots", "holds", "bookings", "payments",
]

STATEMENTS = [
    "CREATE EXTENSION IF NOT EXISTS btree_gist",
    """CREATE FUNCTION set_updated_at() RETURNS trigger AS $$
    BEGIN
        NEW.updated_at = clock_timestamp();
        RETURN NEW;
    END;
    $$ LANGUAGE plpgsql""",
    # ---------------- users ----------------
    f"""CREATE TABLE users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email varchar(320) NOT NULL,
    password_hash varchar(255) NOT NULL,
    full_name varchar(120) NOT NULL,
    role varchar(16) NOT NULL DEFAULT 'user',
    is_active boolean NOT NULL DEFAULT true,
    deleted_at timestamptz,
    {TS},
    CONSTRAINT ck_users_role CHECK (role IN ('user', 'admin'))
    )""",
    """CREATE UNIQUE INDEX uq_users_email_lower
    ON users (lower(email)) WHERE deleted_at IS NULL""",
    # ---------------- venues ----------------
    f"""CREATE TABLE venues (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name varchar(200) NOT NULL,
    address text,
    city varchar(100) NOT NULL,
    timezone varchar(64) NOT NULL DEFAULT 'Asia/Kolkata',
    deleted_at timestamptz,
    {TS}
    )""",
    "CREATE INDEX ix_venues_city ON venues (city) WHERE deleted_at IS NULL",
    # ---------------- rooms ----------------
    f"""CREATE TABLE rooms (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    venue_id uuid NOT NULL REFERENCES venues (id),
    name varchar(120) NOT NULL,
    deleted_at timestamptz,
    {TS},
    CONSTRAINT uq_rooms_id_venue UNIQUE (id, venue_id)
    )""",
    "CREATE INDEX ix_rooms_venue_id ON rooms (venue_id)",
    """CREATE UNIQUE INDEX uq_rooms_venue_name
    ON rooms (venue_id, lower(name)) WHERE deleted_at IS NULL""",
    # ---------------- slots ----------------
    f"""CREATE TABLE slots (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    venue_id uuid NOT NULL,
    room_id uuid NOT NULL,
    start_time timestamptz NOT NULL,
    end_time timestamptz NOT NULL,
    capacity integer NOT NULL,
    booked_count integer NOT NULL DEFAULT 0,
    price_cents integer NOT NULL,
    currency varchar(3) NOT NULL DEFAULT 'INR',
    deleted_at timestamptz,
    {TS},
    CONSTRAINT fk_slots_room_venue FOREIGN KEY (room_id, venue_id)
        REFERENCES rooms (id, venue_id),
    CONSTRAINT ck_slots_time_order CHECK (end_time > start_time),
    CONSTRAINT ck_slots_capacity_positive CHECK (capacity > 0),
    CONSTRAINT ck_slots_no_overbooking
        CHECK (booked_count >= 0 AND booked_count <= capacity),
    CONSTRAINT ck_slots_price_nonneg CHECK (price_cents >= 0),
    CONSTRAINT ex_slots_no_room_overlap EXCLUDE USING gist (
        room_id WITH =,
        tstzrange(start_time, end_time, '[)') WITH &&
    ) WHERE (deleted_at IS NULL)
    )""",
    "CREATE INDEX ix_slots_venue_start ON slots (venue_id, start_time)",
    "CREATE INDEX ix_slots_room_id ON slots (room_id)",
    # ---------------- holds ----------------
    f"""CREATE TABLE holds (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users (id),
    slot_id uuid NOT NULL REFERENCES slots (id),
    quantity integer NOT NULL DEFAULT 1,
    status varchar(16) NOT NULL DEFAULT 'active',
    expires_at timestamptz NOT NULL,
    {TS},
    CONSTRAINT ck_holds_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_holds_status
        CHECK (status IN ('active', 'converted', 'expired', 'released'))
    )""",
    "CREATE INDEX ix_holds_slot_id ON holds (slot_id)",
    "CREATE INDEX ix_holds_user_id ON holds (user_id)",
    "CREATE INDEX ix_holds_status_expires_at ON holds (status, expires_at)",
    """CREATE UNIQUE INDEX uq_holds_one_active_per_user_slot
    ON holds (user_id, slot_id) WHERE status = 'active'""",
    # ---------------- bookings ----------------
    f"""CREATE TABLE bookings (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users (id),
    slot_id uuid NOT NULL REFERENCES slots (id),
    hold_id uuid REFERENCES holds (id),
    quantity integer NOT NULL DEFAULT 1,
    status varchar(16) NOT NULL DEFAULT 'confirmed',
    total_cents integer NOT NULL,
    idempotency_key varchar(128) NOT NULL,
    request_hash varchar(64),
    cancelled_at timestamptz,
    cancelled_by uuid REFERENCES users (id),
    {TS},
    CONSTRAINT uq_bookings_hold_id UNIQUE (hold_id),
    CONSTRAINT uq_bookings_user_idempotency UNIQUE (user_id, idempotency_key),
    CONSTRAINT ck_bookings_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_bookings_total_nonneg CHECK (total_cents >= 0),
    CONSTRAINT ck_bookings_status CHECK (status IN ('confirmed', 'cancelled')),
    CONSTRAINT ck_bookings_cancel_consistency
        CHECK ((status = 'cancelled') = (cancelled_at IS NOT NULL))
    )""",
    "CREATE INDEX ix_bookings_user_id ON bookings (user_id)",
    "CREATE INDEX ix_bookings_slot_id ON bookings (slot_id)",
    "CREATE INDEX ix_bookings_user_created ON bookings (user_id, created_at DESC)",
    """CREATE UNIQUE INDEX uq_bookings_one_active_per_user_slot
    ON bookings (user_id, slot_id) WHERE status = 'confirmed'""",
    # ---------------- payments ----------------
    f"""CREATE TABLE payments (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    booking_id uuid NOT NULL REFERENCES bookings (id),
    amount_cents integer NOT NULL,
    refunded_cents integer NOT NULL DEFAULT 0,
    currency varchar(3) NOT NULL DEFAULT 'INR',
    status varchar(24) NOT NULL DEFAULT 'succeeded',
    provider_ref varchar(64),
    {TS},
    CONSTRAINT uq_payments_booking_id UNIQUE (booking_id),
    CONSTRAINT ck_payments_amount_nonneg CHECK (amount_cents >= 0),
    CONSTRAINT ck_payments_refund_range
        CHECK (refunded_cents >= 0 AND refunded_cents <= amount_cents),
    CONSTRAINT ck_payments_status
        CHECK (status IN ('succeeded', 'partially_refunded', 'refunded'))
    )""",
    # ---------------- audit_logs ----------------
    """CREATE TABLE audit_logs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_id uuid REFERENCES users (id) ON DELETE SET NULL,
    action varchar(64) NOT NULL,
    entity_type varchar(64) NOT NULL,
    entity_id varchar(64),
    details jsonb NOT NULL DEFAULT '{}'::jsonb,
    ip_address varchar(45),
    created_at timestamptz NOT NULL DEFAULT now()
    )""",
    "CREATE INDEX ix_audit_logs_entity ON audit_logs (entity_type, entity_id)",
    "CREATE INDEX ix_audit_logs_actor_id ON audit_logs (actor_id)",
    "CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at)",
]


def upgrade() -> None:
    for stmt in STATEMENTS:
        op.execute(stmt)
    for table in TABLES_WITH_UPDATED_AT:
        op.execute(
            f"CREATE TRIGGER trg_{table}_updated_at BEFORE UPDATE ON {table} "
            "FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
        )


def downgrade() -> None:
    for table in ["audit_logs", "payments", "bookings", "holds",
                  "slots", "rooms", "venues", "users"]:
        op.execute(f"DROP TABLE IF EXISTS {table}")
    op.execute("DROP FUNCTION IF EXISTS set_updated_at()")
