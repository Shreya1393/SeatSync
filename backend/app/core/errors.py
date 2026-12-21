class AppError(Exception):
    status_code = 500
    code = "internal_error"
    default_message = "Internal server error"

    def __init__(self, message: str | None = None, *, details=None, headers=None):
        super().__init__(message or self.default_message)
        self.message = message or self.default_message
        self.details = details
        self.headers = headers


class Unauthorized(AppError):
    status_code = 401
    code = "unauthorized"
    default_message = "Authentication required"

    def __init__(self, message=None, **kw):
        kw.setdefault("headers", {"WWW-Authenticate": "Bearer"})
        super().__init__(message, **kw)


class InvalidCredentials(Unauthorized):
    code = "invalid_credentials"
    default_message = "Invalid email or password"


class InvalidToken(Unauthorized):
    code = "invalid_token"
    default_message = "Invalid or expired token"


class Forbidden(AppError):
    status_code = 403
    code = "forbidden"
    default_message = "You do not have permission to perform this action"


class NotFound(AppError):
    status_code = 404
    code = "not_found"
    default_message = "Resource not found"


class EmailTaken(AppError):
    status_code = 409
    code = "email_taken"
    default_message = "An account with this email already exists"


class BookingNotFound(NotFound):
    code = "booking_not_found"
    default_message = "Booking not found"


class PaymentNotFound(NotFound):
    code = "payment_not_found"
    default_message = "Payment not found"


class IdempotencyKeyInvalid(AppError):
    status_code = 400
    code = "idempotency_key_invalid"
    default_message = "Idempotency-Key header is required (1-128 characters)"


class IdempotencyKeyReuse(AppError):
    status_code = 422
    code = "idempotency_key_reuse"
    default_message = "This Idempotency-Key was already used with a different request"


class HoldExpired(AppError):
    status_code = 409
    code = "hold_expired"
    default_message = "Your hold has expired"


class HoldNotActive(AppError):
    status_code = 409
    code = "hold_not_active"
    default_message = "This hold can no longer be confirmed"


class SoldOut(AppError):
    status_code = 409
    code = "sold_out"
    default_message = "No capacity left in this slot"


class AlreadyBooked(AppError):
    status_code = 409
    code = "already_booked"
    default_message = "You already have a confirmed booking for this slot"


class PaymentFailed(AppError):
    status_code = 402
    code = "payment_failed"
    default_message = "Payment could not be processed; your hold is still active"


class VenueNotFound(NotFound):
    code = "venue_not_found"
    default_message = "Venue not found"


class RoomNotFound(NotFound):
    code = "room_not_found"
    default_message = "Room not found"


class DuplicateName(AppError):
    status_code = 409
    code = "duplicate_name"
    default_message = "A record with this name already exists"


class SlotOverlap(AppError):
    status_code = 409
    code = "slot_overlap"
    default_message = "Another slot already occupies this room at that time"


class HasActiveBookings(AppError):
    status_code = 409
    code = "has_active_bookings"
    default_message = "This change conflicts with existing bookings"


class InvalidSlot(AppError):
    status_code = 422
    code = "invalid_slot"
    default_message = "Invalid slot"


class CancellationClosed(AppError):
    status_code = 409
    code = "cancellation_window_closed"
    default_message = "Bookings can only be cancelled before the slot starts"


class RefundFailed(AppError):
    status_code = 502
    code = "refund_failed"
    default_message = "The refund could not be processed; your booking is unchanged, please retry"


class InvalidRange(AppError):
    status_code = 422
    code = "invalid_range"
    default_message = "Invalid date range"


class WebhookNotFound(NotFound):
    code = "webhook_not_found"
    default_message = "Webhook endpoint not found"


class InvalidWebhookUrl(AppError):
    status_code = 422
    code = "invalid_webhook_url"
    default_message = "Invalid webhook URL"


class RateLimited(AppError):
    status_code = 429
    code = "rate_limited"
    default_message = "Too many requests"

    def __init__(self, *, retry_after: int, limit: int):
        super().__init__(
            f"Too many requests. Retry in {retry_after}s.",
            details={"retry_after_seconds": retry_after, "limit": limit},
            headers={
                "Retry-After": str(retry_after),
                "X-RateLimit-Limit": str(limit),
                "X-RateLimit-Remaining": "0",
            },
        )
