import base64
import hashlib
import hmac
import json
import secrets
import string
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone


def generate_password(length=10):
    letters = string.ascii_letters
    return "".join(secrets.choice(letters) for _ in range(6))


def generate_otp():
    return "".join(secrets.choice(string.digits) for _ in range(6))


def email_is_configured():
    provider = getattr(settings, "EMAIL_PROVIDER", "smtp")
    if provider == "resend":
        return bool(getattr(settings, "RESEND_CONFIGURED", False))
    return bool(getattr(settings, "EMAIL_CONFIGURED", False))


def deliver_email(subject, message, recipients):
    provider = getattr(settings, "EMAIL_PROVIDER", "smtp")

    if provider == "resend":
        if not email_is_configured():
            raise ValueError("Resend email delivery is not configured.")

        payload = json.dumps(
            {
                "from": settings.DEFAULT_FROM_EMAIL,
                "to": recipients,
                "subject": subject,
                "text": message,
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            settings.RESEND_API_URL,
            data=payload,
            headers={
                "Authorization": f"Bearer {settings.RESEND_API_KEY}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise ValueError("Unable to send email through Resend.") from exc

    if not email_is_configured():
        raise ValueError("SMTP email delivery is not configured.")
    return send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, recipients, fail_silently=False)


def send_account_password_email(student, plain_password):
    if not email_is_configured():
        raise ValueError("Email delivery is not configured.")
    subject = "Welcome to ByteAcadomy"
    message = (
        f"Hello {student.name or 'Student'},\n\n"
        "Your ByteAcadomy account has been created successfully.\n"
        f"Email: {student.email}\n"
        f"Login Password: {plain_password}\n\n"
        "Please login and change your password from the student portal.\n"
    )
    deliver_email(subject, message, [student.email])


def send_password_reset_otp(student, otp):
    if not email_is_configured():
        raise ValueError("Email delivery is not configured.")
    subject = "ByteAcadomy Password Reset OTP"
    message = (
        f"Hello {student.name or 'Student'},\n\n"
        f"Your ByteAcadomy password reset OTP is: {otp}\n"
        "This OTP is valid for 10 minutes.\n"
        "If you did not request this, please ignore the email.\n"
    )
    deliver_email(subject, message, [student.email])


def send_course_purchase_email(student, course, enrollment):
    if not email_is_configured():
        raise ValueError("Email delivery is not configured.")
    subject = f"Course Purchase Successful - {course.title}"
    purchase_date = timezone.localtime(enrollment.purchased_at).strftime("%d %b %Y %I:%M %p") if enrollment.purchased_at else "just now"
    message = (
        f"Hello {student.name or 'Student'},\n\n"
        "Your course purchase was successful.\n"
        f"Course: {course.title}\n"
        f"Amount: {course.price}\n"
        f"Purchased on: {purchase_date}\n\n"
        "You can now login to Byte Academy and start learning from your student portal.\n"
        "Thank you for learning with us.\n"
    )
    deliver_email(subject, message, [student.email])


def otp_is_valid(student, submitted_otp):
    if not student.reset_otp or not student.reset_otp_created_at:
        return False
    age = timezone.now() - student.reset_otp_created_at
    return age.total_seconds() <= 600 and student.reset_otp == submitted_otp


def create_razorpay_order(amount_paise, receipt):
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        raise ValueError("Razorpay keys are not configured.")

    payload = json.dumps(
        {
            "amount": amount_paise,
            "currency": settings.RAZORPAY_CURRENCY,
            "receipt": receipt,
            "payment_capture": 1,
        }
    ).encode("utf-8")

    token = base64.b64encode(
        f"{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}".encode("utf-8")
    ).decode("utf-8")

    request = urllib.request.Request(
        "https://api.razorpay.com/v1/orders",
        data=payload,
        headers={
            "Authorization": f"Basic {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise ValueError("Unable to create Razorpay order.") from exc


def verify_razorpay_signature(order_id, payment_id, signature):
    if not settings.RAZORPAY_KEY_SECRET:
        return False
    generated = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
        f"{order_id}|{payment_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(generated, signature)


def paypal_is_configured():
    return bool(getattr(settings, "PAYPAL_CLIENT_ID", "") and getattr(settings, "PAYPAL_CLIENT_SECRET", ""))


def _paypal_base_url():
    if getattr(settings, "PAYPAL_ENV", "sandbox") == "live":
        return "https://api-m.paypal.com"
    return "https://api-m.sandbox.paypal.com"


def _paypal_access_token():
    if not paypal_is_configured():
        raise ValueError("PayPal is not configured.")

    credentials = base64.b64encode(
        f"{settings.PAYPAL_CLIENT_ID}:{settings.PAYPAL_CLIENT_SECRET}".encode("utf-8")
    ).decode("utf-8")
    request = urllib.request.Request(
        f"{_paypal_base_url()}/v1/oauth2/token",
        data=urllib.parse.urlencode({"grant_type": "client_credentials"}).encode("utf-8"),
        headers={
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise ValueError("Unable to connect to PayPal.") from exc

    token = payload.get("access_token")
    if not token:
        raise ValueError("Unable to authenticate with PayPal.")
    return token


def create_paypal_order(course, enrollment):
    token = _paypal_access_token()
    payload = json.dumps(
        {
            "intent": "CAPTURE",
            "purchase_units": [
                {
                    "reference_id": f"course-{course.id}",
                    "custom_id": str(enrollment.id),
                    "description": course.title,
                    "amount": {
                        "currency_code": getattr(settings, "SITE_CURRENCY", "USD"),
                        "value": f"{course.price:.2f}",
                    },
                }
            ],
        }
    ).encode("utf-8")

    request = urllib.request.Request(
        f"{_paypal_base_url()}/v2/checkout/orders",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise ValueError("Unable to create PayPal order.") from exc


def capture_paypal_order(order_id):
    token = _paypal_access_token()
    request = urllib.request.Request(
        f"{_paypal_base_url()}/v2/checkout/orders/{order_id}/capture",
        data=b"{}",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise ValueError("Unable to capture PayPal payment.") from exc
