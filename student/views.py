from functools import wraps
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.db import OperationalError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from user.models import Course, Enrollment, category, mylecture, mytask, notes, softwarekit, submittedtask, tblregister
from user.utils import (
    create_razorpay_order,
    paypal_is_configured,
    send_course_purchase_email,
    verify_razorpay_signature,
)


def _student_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.session.get("email"):
            messages.info(request, "Please login first.")
            return redirect("login")
        return view_func(request, *args, **kwargs)

    return wrapper


def _current_student(request):
    return get_object_or_404(tblregister.objects.select_related("batch"), email=request.session.get("email"))


def _visible_courses(student):
    courses = Course.objects.filter(is_active=True).select_related("category", "batch")
    if student.batch_id:
        courses = courses.filter(Q(batch_id=student.batch_id) | Q(batch__isnull=True))
    return courses


def _paid_course_ids(student):
    return set(
        Enrollment.objects.filter(student=student, payment_status="paid").values_list("course_id", flat=True)
    )


def _build_learning_streak(student):
    today = timezone.localdate()
    activity_days = {
        today,
        student.regdate.date() if student.regdate else today,
    }

    enrollment_days = Enrollment.objects.filter(student=student, payment_status="paid").values_list(
        "purchased_at", flat=True
    )
    for purchased_at in enrollment_days:
        if purchased_at:
            activity_days.add(timezone.localtime(purchased_at).date())

    submission_days = submittedtask.objects.filter(student=student).values_list("submitted_at", flat=True)
    for submitted_at in submission_days:
        if submitted_at:
            activity_days.add(timezone.localtime(submitted_at).date())

    streak = 0
    cursor = today
    while cursor in activity_days:
        streak += 1
        cursor -= timedelta(days=1)

    last_activity = max(activity_days) if activity_days else today
    return {
        "days": streak or 1,
        "last_activity": last_activity,
        "label": "On fire" if streak >= 7 else "Steady" if streak >= 3 else "Started",
    }


def _build_next_recommendation(student, paid_course_ids):
    today = timezone.localdate()

    pending_task = (
        mytask.objects.filter(is_published=True)
        .filter(_accessible_content_filter(student, paid_course_ids))
        .exclude(submissions__student=student)
        .select_related("course")
        .order_by("due_date", "-posted_date", "-id")
        .first()
    )
    if pending_task:
        is_overdue = bool(pending_task.due_date and pending_task.due_date < today)
        return {
            "eyebrow": "Next Recommended Step",
            "title": pending_task.title,
            "description": (
                "This assignment is overdue. Submit it first to keep your momentum safe."
                if is_overdue
                else "This assignment is your nearest pending milestone. Finishing it will unlock stronger progress."
            ),
            "meta": pending_task.course.title if pending_task.course else "General task",
            "cta_label": "Submit task",
            "cta_url": f"/student/task/{pending_task.id}/submit/",
            "secondary_label": "View all tasks",
            "secondary_url": "/student/task/",
            "tone": "urgent" if is_overdue else "focus",
        }

    active_learning = (
        Enrollment.objects.filter(student=student, payment_status="paid")
        .select_related("course")
        .order_by("-purchased_at", "-created_at")
        .first()
    )
    if active_learning:
        return {
            "eyebrow": "Next Recommended Step",
            "title": f"Continue {active_learning.course.title}",
            "description": "You already unlocked this course. Resume lectures and keep your streak growing.",
            "meta": "Purchased course",
            "cta_label": "Open course",
            "cta_url": f"/student/course/{active_learning.course.slug}/",
            "secondary_label": "My learning",
            "secondary_url": "/student/my-learning/",
            "tone": "progress",
        }

    suggested_course = _visible_courses(student).order_by("-created_at").first()
    if suggested_course:
        return {
            "eyebrow": "Next Recommended Step",
            "title": f"Explore {suggested_course.title}",
            "description": "This is a good next course to start from your visible catalog and build momentum.",
            "meta": suggested_course.category.title if suggested_course.category else "Course suggestion",
            "cta_label": "View course",
            "cta_url": f"/student/course/{suggested_course.slug}/",
            "secondary_label": "Browse courses",
            "secondary_url": "/student/courses/",
            "tone": "explore",
        }

    return {
        "eyebrow": "Next Recommended Step",
        "title": "Complete your profile",
        "description": "Add your latest details so your dashboard stays personalized and ready for new learning paths.",
        "meta": "Profile setup",
        "cta_label": "Open profile",
        "cta_url": "/student/profile/",
        "secondary_label": "Dashboard",
        "secondary_url": "/student/dashboard/",
        "tone": "explore",
    }


def _accessible_content_filter(student, paid_course_ids):
    query = Q(course__isnull=True) | Q(course_id__in=paid_course_ids) | Q(course__price=0)
    if student.batch_id:
        query &= Q(batch_id=student.batch_id) | Q(batch__isnull=True)
    return query


def _student_context(request):
    student = _current_student(request)
    paid_ids = _paid_course_ids(student)
    courses = _visible_courses(student)
    categories = category.objects.all().order_by("title")
    if student.batch_id:
        categories = categories.filter(batch_name_id=student.batch_id)
    return {
        "student_user": student,
        "paid_course_ids": paid_ids,
        "courses": courses,
        "categories": categories,
        "course_total": courses.count(),
        "paid_total": len(paid_ids),
        "lecture_total": mylecture.objects.filter(is_published=True).filter(
            _accessible_content_filter(student, paid_ids)
        ).count(),
        "notes_total": notes.objects.filter(is_published=True).filter(
            _accessible_content_filter(student, paid_ids)
        ).count(),
        "task_total": mytask.objects.filter(is_published=True).filter(
            _accessible_content_filter(student, paid_ids)
        ).count(),
    }


def _notify_purchase(request, student, course, enrollment):
    try:
        send_course_purchase_email(student, course, enrollment)
        messages.success(request, "Course purchased successfully. A confirmation email has been sent.")
    except Exception:
        messages.success(request, "Course purchased successfully. You can start learning now.")


@_student_required
def dashboard(request):
    context = _student_context(request)
    context["recent_courses"] = context["courses"][:3]
    context["recent_tasks"] = (
        mytask.objects.filter(is_published=True)
        .filter(_accessible_content_filter(context["student_user"], context["paid_course_ids"]))
        .select_related("course")
        .order_by("-posted_date", "-id")[:4]
    )
    context["learning_streak"] = _build_learning_streak(context["student_user"])
    context["next_step"] = _build_next_recommendation(context["student_user"], context["paid_course_ids"])
    return render(request, "student/dashboard.html", context)


@_student_required
def course_catalog(request):
    context = _student_context(request)
    context["selected_category"] = request.GET.get("category")
    if context["selected_category"]:
        context["courses"] = context["courses"].filter(category_id=context["selected_category"])
    return render(request, "student/course_catalog.html", context)


@_student_required
def course_detail(request, slug):
    context = _student_context(request)
    student = context["student_user"]
    course = get_object_or_404(_visible_courses(student), slug=slug)
    is_unlocked = course.price == 0 or course.id in context["paid_course_ids"]

    lectures_qs = course.lectures.filter(is_published=True).order_by("-posted_date", "-id")
    notes_qs = course.notes.filter(is_published=True).order_by("-posted_date", "-id")
    tasks_qs = course.tasks.filter(is_published=True).order_by("-posted_date", "-id")

    context.update(
        {
            "course": course,
            "is_unlocked": is_unlocked,
            "lectures": lectures_qs if is_unlocked else lectures_qs[:2],
            "notes": notes_qs if is_unlocked else notes_qs[:2],
            "tasks": tasks_qs if is_unlocked else tasks_qs[:2],
        }
    )
    return render(request, "student/course_detail.html", context)


@_student_required
def mycategory(request):
    context = _student_context(request)
    return render(request, "student/category.html", context)


@_student_required
def lecturecat(request):
    return redirect("student:categories")


@_student_required
def lectures(request):
    context = _student_context(request)
    student = context["student_user"]
    lectures_qs = (
        mylecture.objects.filter(is_published=True)
        .filter(_accessible_content_filter(student, context["paid_course_ids"]))
        .select_related("course", "category")
        .order_by("-posted_date", "-id")
    )
    if request.GET.get("cid"):
        lectures_qs = lectures_qs.filter(category_id=request.GET.get("cid"))
    if request.GET.get("course"):
        lectures_qs = lectures_qs.filter(course__slug=request.GET.get("course"))
    context["lectures"] = lectures_qs
    return render(request, "student/lectures.html", context)


@_student_required
def enotes(request):
    context = _student_context(request)
    student = context["student_user"]
    notes_qs = (
        notes.objects.filter(is_published=True)
        .filter(_accessible_content_filter(student, context["paid_course_ids"]))
        .select_related("course")
        .order_by("-posted_date", "-id")
    )
    if request.GET.get("course"):
        notes_qs = notes_qs.filter(course__slug=request.GET.get("course"))
    context["notes"] = notes_qs
    return render(request, "student/enotes.html", context)


@_student_required
def profile(request):
    context = _student_context(request)
    student = context["student_user"]
    if request.method == "POST":
        student.name = request.POST.get("name")
        student.mobile = request.POST.get("mobile")
        student.address = request.POST.get("address")
        if request.FILES.get("picture"):
            student.picture = request.FILES.get("picture")
        student.save()
        request.session["name"] = student.name or ""
        request.session["userpic"] = student.picture.name if student.picture else ""
        messages.success(request, "Profile updated successfully.")
        return redirect("student:profile")
    return render(request, "student/profile.html", context)


@_student_required
def signout(request):
    response = redirect("login")
    try:
        request.session.flush()
    except OperationalError:
        # Fallback for readonly SQLite environments: avoid touching the
        # session store again and only remove the browser cookie.
        session_cookie = settings.SESSION_COOKIE_NAME
        response.delete_cookie(session_cookie)
    else:
        messages.success(request, "Signed out successfully.")
    return response


@_student_required
def software(request):
    context = _student_context(request)
    context["softwarekits"] = softwarekit.objects.all().order_by("-posted_date", "-id")
    return render(request, "student/softwarekit.html", context)


@_student_required
def task(request):
    context = _student_context(request)
    student = context["student_user"]
    tasks_qs = (
        mytask.objects.filter(is_published=True)
        .filter(_accessible_content_filter(student, context["paid_course_ids"]))
        .select_related("course")
        .order_by("-posted_date", "-id")
    )
    context["tasks"] = tasks_qs
    context["submitted_task_ids"] = set(
        submittedtask.objects.filter(student=student).values_list("task_id", flat=True)
    )
    return render(request, "student/task.html", context)


@_student_required
def tsubmitted(request, task_id=None):
    if task_id is None:
        task_id = request.GET.get("tid")
    context = _student_context(request)
    student = context["student_user"]
    task_item = get_object_or_404(mytask, id=task_id)

    if request.method == "POST":
        upload = request.FILES.get("FU")
        if not upload:
            messages.error(request, "Please upload your assignment file.")
            return redirect("student:task_submit", task_id=task_item.id)

        existing = submittedtask.objects.filter(student=student, task=task_item).first()
        if existing:
            messages.error(request, "This task has already been submitted.")
            return redirect("student:tasks")

        submittedtask.objects.create(
            title=task_item.title,
            tid=task_item.id,
            task=task_item,
            student=student,
            userid=student.email,
            upload_task=upload,
        )
        messages.success(request, "Task submitted successfully.")
        return redirect("student:tasks")

    context["task_item"] = task_item
    return render(request, "student/tsubmitted.html", context)


@_student_required
def my_learning(request):
    context = _student_context(request)
    context["enrollments"] = (
        Enrollment.objects.filter(student=context["student_user"], payment_status="paid")
        .select_related("course")
        .order_by("-purchased_at", "-created_at")
    )
    return render(request, "student/my_learning.html", context)


@_student_required
def purchase_course(request, slug):
    context = _student_context(request)
    student = context["student_user"]
    course = get_object_or_404(_visible_courses(student), slug=slug)

    enrollment, _ = Enrollment.objects.get_or_create(
        student=student,
        course=course,
        defaults={"amount": course.price, "payment_status": "pending"},
    )
    enrollment.amount = course.price

    if course.price <= 0:
        enrollment.payment_status = "paid"
        enrollment.purchased_at = timezone.now()
        enrollment.save()
        _notify_purchase(request, student, course, enrollment)
        return redirect("student:course_detail", slug=course.slug)

    if enrollment.payment_status == "paid":
        messages.info(request, "You have already purchased this course.")
        return redirect("student:course_detail", slug=course.slug)

    selected_mode = settings.PAYMENT_GATEWAY_MODE
    if selected_mode == "paypal" and not paypal_is_configured():
        messages.warning(request, "PayPal setup is incomplete. Falling back to demo mode.")
        selected_mode = "demo"

    payment_context = {"mode": selected_mode, "course": course, "enrollment": enrollment}
    if settings.PAYMENT_GATEWAY_MODE == "razorpay":
        try:
            order_data = create_razorpay_order(int(course.price * 100), f"course-{course.id}-{student.email}")
            enrollment.gateway_order_id = order_data.get("id", "")
            enrollment.save(update_fields=["amount", "gateway_order_id"])
            payment_context["order_data"] = order_data
            payment_context["razorpay_key_id"] = settings.RAZORPAY_KEY_ID
        except Exception:
            messages.warning(request, "Razorpay setup is incomplete. Falling back to demo mode.")
            payment_context["mode"] = "demo"
            enrollment.save(update_fields=["amount"])
    else:
        enrollment.save(update_fields=["amount"])

    if payment_context["mode"] == "paypal":
        payment_context["paypal_client_id"] = settings.PAYPAL_CLIENT_ID
        payment_context["paypal_currency"] = settings.SITE_CURRENCY
        payment_context["paypal_env"] = settings.PAYPAL_ENV

    context.update(payment_context)
    return render(request, "student/purchase_course.html", context)


@_student_required
def verify_payment(request, slug):
    if request.method != "POST":
        return redirect("student:course_detail", slug=slug)

    context = _student_context(request)
    student = context["student_user"]
    course = get_object_or_404(_visible_courses(student), slug=slug)
    enrollment = get_object_or_404(Enrollment, student=student, course=course)

    if settings.PAYMENT_GATEWAY_MODE == "razorpay":
        order_id = request.POST.get("razorpay_order_id", "")
        payment_id = request.POST.get("razorpay_payment_id", "")
        signature = request.POST.get("razorpay_signature", "")
        if verify_razorpay_signature(order_id, payment_id, signature):
            enrollment.payment_status = "paid"
            enrollment.gateway_order_id = order_id
            enrollment.gateway_payment_id = payment_id
            enrollment.gateway_signature = signature
            enrollment.purchased_at = timezone.now()
            enrollment.save()
            _notify_purchase(request, student, course, enrollment)
        else:
            enrollment.payment_status = "failed"
            enrollment.save(update_fields=["payment_status"])
            messages.error(request, "Payment verification failed.")
    else:
        enrollment.payment_status = "paid"
        enrollment.gateway_payment_id = "DEMO-PAYMENT"
        enrollment.purchased_at = timezone.now()
        enrollment.save()
        _notify_purchase(request, student, course, enrollment)

    return redirect("student:course_detail", slug=course.slug)


def _legacy_course_redirect():
    return redirect("student:courses")


@_student_required
def python(request):
    return _legacy_course_redirect()


@_student_required
def bootstrap(request):
    return _legacy_course_redirect()


@_student_required
def java(request):
    return _legacy_course_redirect()


@_student_required
def csharp(request):
    return _legacy_course_redirect()


@_student_required
def clanguage(request):
    return _legacy_course_redirect()


@_student_required
def php(request):
    return _legacy_course_redirect()
