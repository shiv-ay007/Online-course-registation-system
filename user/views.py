from django.contrib import messages
from django.contrib.auth.hashers import check_password, identify_hasher, make_password
from django.conf import settings
from django.db import OperationalError
from django.db import transaction
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import Course, Enrollment, batch, category, tblcontact, tblgallery, tblregister
from .utils import (
    capture_paypal_order,
    create_paypal_order,
    email_is_configured,
    generate_otp,
    generate_password,
    otp_is_valid,
    paypal_is_configured,
    send_account_password_email,
    send_password_reset_otp,
)


def _public_context():
    featured_courses = Course.objects.filter(is_active=True).select_related("category", "batch")[:6]
    return {
        "featured_courses": featured_courses,
        "course_count": Course.objects.filter(is_active=True).count(),
        "student_count": tblregister.objects.count(),
        "category_count": category.objects.count(),
    }


def _set_student_session(request, student):
    request.session["name"] = student.name or ""
    request.session["userpic"] = student.picture.name if student.picture else ""
    request.session["email"] = student.email
    request.session["batch"] = str(student.batch_id or "")


def _session_student(request):
    email = request.session.get("email")
    if not email:
        return None
    return tblregister.objects.select_related("batch").filter(email=email).first()


def _public_course_queryset(request):
    courses = Course.objects.filter(is_active=True).select_related("category", "batch")
    student = _session_student(request)
    if student and student.batch_id:
        courses = courses.filter(batch_id=student.batch_id)
    return courses


def _paid_course_ids(student):
    if not student:
        return set()
    return set(
        Enrollment.objects.filter(student=student, payment_status="paid").values_list("course_id", flat=True)
    )


def _password_matches(student, raw_password):
    if not student.password:
        return False
    try:
        identify_hasher(student.password)
        return check_password(raw_password, student.password)
    except Exception:
        if student.password == raw_password:
            student.password = make_password(raw_password)
            student.save(update_fields=["password"])
            return True
    return False


def index(request):
    if request.method == "POST":
        tblcontact.objects.create(
            name=request.POST.get("name"),
            mobile=request.POST.get("mob"),
            email=request.POST.get("email"),
            message=request.POST.get("msg"),
        )
        messages.success(request, "Thank you for contacting Byte Academy. We will reach out soon.")
        return redirect("home")
    context = _public_context()
    student = _session_student(request)
    context["student_user"] = student
    context["paid_course_ids"] = _paid_course_ids(student)
    context["featured_courses"] = _public_course_queryset(request)[:6]
    return render(request, "index.html", context)


def about(request):
    context = _public_context()
    context["batches"] = batch.objects.annotate(student_total=Count("tblregister")).order_by("batchname")
    return render(request, "about.html", context)


def team(request):
    return render(request, "team.html", _public_context())


def gallery(request):
    context = _public_context()
    context["gal"] = tblgallery.objects.all().order_by("-id")
    return render(request, "gallery.html", context)


def services(request):
    context = _public_context()
    context["services_data"] = [
        {"title": "Live Classes", "description": "Structured batches, recorded sessions and mentor support."},
        {"title": "Assignments", "description": "Practice tasks with upload, evaluation and progress tracking."},
        {"title": "Placement Focus", "description": "Industry-ready curriculum, projects and interview preparation."},
    ]
    return render(request, "services.html", context)


def courses(request):
    context = _public_context()
    student = _session_student(request)
    context["student_user"] = student
    context["paid_course_ids"] = _paid_course_ids(student)
    context["courses"] = _public_course_queryset(request)
    return render(request, "courses.html", context)


def course_detail_public(request, slug):
    course = get_object_or_404(_public_course_queryset(request), slug=slug)
    student = _session_student(request)
    can_access_student_view = False
    feature_list = [feature.strip() for feature in (course.features or "").splitlines() if feature.strip()]
    paid_course_ids = _paid_course_ids(student)
    is_unlocked = course.price == 0 or course.id in paid_course_ids

    if student:
        can_access_student_view = course.batch_id is None or student.batch_id == course.batch_id

    context = _public_context()
    context.update(
        {
            "course": course,
            "student_user": student,
            "can_access_student_view": can_access_student_view,
            "is_unlocked": is_unlocked,
            "paid_course_ids": paid_course_ids,
            "feature_list": feature_list,
        }
    )
    return render(request, "course_detail.html", context)


@require_POST
def create_paypal_checkout_order(request, slug):
    if not request.session.get("email"):
        return JsonResponse({"error": "Please login first."}, status=401)

    from user.models import Enrollment

    student = get_object_or_404(tblregister.objects.select_related("batch"), email=request.session.get("email"))
    course = get_object_or_404(Course.objects.filter(is_active=True), slug=slug)
    if course.batch_id and student.batch_id != course.batch_id:
        return JsonResponse({"error": "This course is not available for your batch."}, status=403)
    if not paypal_is_configured():
        return JsonResponse({"error": "PayPal is not configured yet."}, status=400)

    enrollment, _ = Enrollment.objects.get_or_create(
        student=student,
        course=course,
        defaults={"amount": course.price, "payment_status": "pending"},
    )
    enrollment.amount = course.price
    enrollment.save(update_fields=["amount"])

    try:
        order_data = create_paypal_order(course, enrollment)
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    enrollment.gateway_order_id = order_data.get("id", "")
    enrollment.save(update_fields=["gateway_order_id"])
    return JsonResponse({"id": order_data.get("id", "")})


@require_POST
def capture_paypal_checkout_order(request, slug):
    if not request.session.get("email"):
        return JsonResponse({"error": "Please login first."}, status=401)

    from user.models import Enrollment

    student = get_object_or_404(tblregister.objects.select_related("batch"), email=request.session.get("email"))
    course = get_object_or_404(Course.objects.filter(is_active=True), slug=slug)
    enrollment = get_object_or_404(Enrollment, student=student, course=course)
    order_id = request.POST.get("order_id", "")

    if not order_id or order_id != enrollment.gateway_order_id:
        return JsonResponse({"error": "Invalid PayPal order id."}, status=400)

    try:
        capture_data = capture_paypal_order(order_id)
    except Exception as exc:
        enrollment.payment_status = "failed"
        enrollment.save(update_fields=["payment_status"])
        return JsonResponse({"error": str(exc)}, status=400)

    if capture_data.get("status") == "COMPLETED":
        enrollment.payment_status = "paid"
        enrollment.gateway_payment_id = (
            capture_data.get("purchase_units", [{}])[0]
            .get("payments", {})
            .get("captures", [{}])[0]
            .get("id", "")
        )
        enrollment.purchased_at = timezone.now()
        enrollment.save(update_fields=["payment_status", "gateway_payment_id", "purchased_at"])
        return JsonResponse({"success": True, "redirect_url": f"/student/course/{course.slug}/"})

    enrollment.payment_status = "failed"
    enrollment.save(update_fields=["payment_status"])
    return JsonResponse({"error": "Payment was not completed."}, status=400)


def login(request):
    if request.method == "POST":
        email = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("passwd") or ""
        student = tblregister.objects.filter(email=email).select_related("batch").first()

        if student and _password_matches(student, password):
            _set_student_session(request, student)
            messages.success(request, "Login successful. Welcome back!")
            return redirect("student:dashboard")

        if student:
            messages.error(request, "Password is incorrect. Please try again.")
        else:
            messages.error(request, "This email is not registered. Please register first.")

    return render(request, "login.html", {"page_title": "Student Login"})


def register(request):
    batches = batch.objects.all().order_by("batchname")
    if request.method == "POST":
        email = (request.POST.get("email") or "").strip().lower()
        if tblregister.objects.filter(email=email).exists():
            messages.error(request, "This email is already registered. Please login or use Forgot Password.")
            return redirect("register")

        selected_batch = batch.objects.filter(id=request.POST.get("batch")).first()
        plain_password = generate_password()
        try:
            with transaction.atomic():
                student = tblregister.objects.create(
                    name=request.POST.get("name"),
                    email=email,
                    mobile=request.POST.get("mob"),
                    password=make_password(plain_password),
                    picture=request.FILES.get("fu"),
                    address=request.POST.get("address"),
                    batch=selected_batch,
                    regdate=timezone.now(),
                    generated_password_sent_at=timezone.now(),
                )
        except Exception:
            messages.error(request, "Registration could not be completed. Please try again.")
            return redirect("register")

        if not tblregister.objects.filter(email=email).exists():
            messages.error(request, "Registration was not saved properly. Please try again.")
            return redirect("register")

        try:
            send_account_password_email(student, plain_password)
            messages.success(request, "Registration complete. Your ByteAcadomy login password has been sent to your email.")
        except Exception:
            if email_is_configured():
                messages.error(request, "Registration completed, but the password email could not be sent. Please try again.")
            else:
                messages.warning(
                    request,
                    f"Registration completed, but the email service is not configured yet. Temporary password: {plain_password}",
                )
        return redirect("login")

    return render(request, "register.html", {"batches": batches, "page_title": "Create Account"})


def forgot_password(request):
    if request.method == "POST":
        email = (request.POST.get("email") or "").strip().lower()
        student = tblregister.objects.filter(email=email).first()
        if not student:
            messages.error(request, "No account found for this email.")
            return redirect("forgot_password")

        otp = generate_otp()
        student.reset_otp = otp
        student.reset_otp_created_at = timezone.now()
        student.save(update_fields=["reset_otp", "reset_otp_created_at"])
        request.session["reset_email"] = student.email
        request.session["otp_verified"] = False

        try:
            send_password_reset_otp(student, otp)
            messages.success(request, "OTP has been sent to your email address.")
        except Exception:
            if email_is_configured():
                messages.error(request, "OTP could not be sent right now. Please try again.")
            else:
                messages.warning(request, f"Email service is not configured yet. Temporary OTP: {otp}")
        return redirect("verify_otp")

    return render(request, "forgot_password.html")


def verify_otp(request):
    email = request.session.get("reset_email")
    if not email:
        messages.info(request, "Please start password reset again.")
        return redirect("forgot_password")

    student = get_object_or_404(tblregister, email=email)
    if request.method == "POST":
        otp = (request.POST.get("otp") or "").strip()
        if otp_is_valid(student, otp):
            request.session["otp_verified"] = True
            messages.success(request, "OTP verified. You can now set a new password.")
            return redirect("reset_password")
        messages.error(request, "Invalid or expired OTP.")

    return render(request, "verify_otp.html", {"reset_email": email})


def reset_password(request):
    email = request.session.get("reset_email")
    if not email or not request.session.get("otp_verified"):
        messages.info(request, "Please verify OTP first.")
        return redirect("forgot_password")

    student = get_object_or_404(tblregister, email=email)
    if request.method == "POST":
        password = request.POST.get("password") or ""
        confirm_password = request.POST.get("confirm_password") or ""

        if len(password) < 6:
            messages.error(request, "Password must be at least 6 characters.")
        elif password != confirm_password:
            messages.error(request, "Passwords do not match.")
        else:
            student.password = make_password(password)
            student.reset_otp = ""
            student.reset_otp_created_at = None
            student.save(update_fields=["password", "reset_otp", "reset_otp_created_at"])
            request.session.pop("reset_email", None)
            request.session.pop("otp_verified", None)
            messages.success(request, "Password updated successfully. Please login.")
            return redirect("login")

    return render(request, "reset_password.html", {"reset_email": email})


def logout(request):
    response = redirect("home")
    try:
        request.session.flush()
    except OperationalError:
        # Do not mutate request.session here because readonly SQLite can raise
        # again on any session write attempt. Clearing the browser cookie is
        # enough to sign the user out from the client side.
        response.delete_cookie(settings.SESSION_COOKIE_NAME)
    else:
        messages.success(request, "You have been logged out.")
    return response


def contact(request):
    if request.method == "POST":
        tblcontact.objects.create(
            name=request.POST.get("name"),
            mobile=request.POST.get("mob"),
            email=request.POST.get("email"),
            message=request.POST.get("msg"),
        )
        messages.success(request, "Your message has been received.")
        return redirect("contact")
    return render(request, "contact.html", _public_context())

