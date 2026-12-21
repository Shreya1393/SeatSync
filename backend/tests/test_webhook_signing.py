import pytest

from app.services.webhooks import UnsafeWebhookURL, sign, validate_webhook_url, verify_signature

SECRET = "whsec_test"
BODY = b'{"id":"1","type":"booking.confirmed"}'


def test_signature_roundtrip_and_header_format():
    header = sign(SECRET, BODY, 1_700_000_000)
    assert header.startswith("t=1700000000,v1=")
    assert verify_signature(SECRET, BODY, header, now=1_700_000_100)


def test_tampering_wrong_secret_and_malformed_headers_fail():
    header = sign(SECRET, BODY, 1_700_000_000)
    assert not verify_signature(SECRET, BODY + b" ", header, now=1_700_000_000)
    assert not verify_signature("whsec_other", BODY, header, now=1_700_000_000)
    for bad in ("", "garbage", "t=abc,v1=00", "v1=00", "t=1700000000"):
        assert not verify_signature(SECRET, BODY, bad, now=1_700_000_000)


def test_old_and_future_timestamps_are_rejected():
    header = sign(SECRET, BODY, 1_700_000_000)
    assert verify_signature(SECRET, BODY, header, now=1_700_000_300)
    assert not verify_signature(SECRET, BODY, header, now=1_700_000_301)
    assert not verify_signature(SECRET, BODY, header, now=1_699_999_600)


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/x", "http://10.0.0.5/x", "http://169.254.169.254/latest/meta-data",
    "http://[::1]/x", "http://192.168.1.10:8080/x", "http://100.64.0.1/x", "http://localhost/x",
    "http://[::ffff:10.0.0.1]/x",
])
def test_private_and_internal_targets_are_rejected(url):
    with pytest.raises(UnsafeWebhookURL):
        validate_webhook_url(url, allow_private=False, require_https=False)


@pytest.mark.parametrize("url", [
    "ftp://93.184.216.34/x", "https://user:pw@93.184.216.34/x", "https:///nohost",
    "not a url", "http://93.184.216.34:99999/x", "https://" + "a" * 2100 + ".com",
])
def test_malformed_or_unsupported_urls_are_rejected(url):
    with pytest.raises(UnsafeWebhookURL):
        validate_webhook_url(url, allow_private=False, require_https=False)


def test_public_addresses_pass_and_https_can_be_required():
    validate_webhook_url("https://93.184.216.34/hook", allow_private=False, require_https=True)
    validate_webhook_url("http://93.184.216.34/hook", allow_private=False, require_https=False)
    with pytest.raises(UnsafeWebhookURL):
        validate_webhook_url("http://93.184.216.34/hook", allow_private=False, require_https=True)


def test_private_targets_can_be_explicitly_allowed_for_local_testing():
    validate_webhook_url("http://127.0.0.1:9000/hook", allow_private=True, require_https=False)
