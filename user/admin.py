from django.contrib import admin

from .models import (
    Course,
    Enrollment,
    batch,
    category,
    mylecture,
    mytask,
    notes,
    softwarekit,
    submittedtask,
    tblcontact,
    tblgallery,
    tblregister,
)


@admin.register(batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ("id", "batchname")


@admin.register(tblregister)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "mobile", "batch", "regdate")
    search_fields = ("name", "email", "mobile")
    list_filter = ("batch",)


@admin.register(tblcontact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "mobile", "created_at")
    search_fields = ("name", "email", "mobile")


@admin.register(tblgallery)
class GalleryAdmin(admin.ModelAdmin):
    list_display = ("id", "title")


@admin.register(category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("title", "batch_name")
    list_filter = ("batch_name",)


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "batch", "price", "is_active", "created_at")
    list_filter = ("is_active", "category", "batch")
    search_fields = ("title", "summary", "description")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "course", "amount", "payment_status", "purchased_at")
    list_filter = ("payment_status", "course")
    search_fields = ("student__email", "course__title", "gateway_order_id", "gateway_payment_id")


@admin.register(mylecture)
class LectureAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "category", "batch", "posted_date", "is_published")
    list_filter = ("is_published", "category", "batch", "course")
    search_fields = ("title", "video_info", "vlink")


@admin.register(notes)
class NotesAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "batch", "posted_date", "is_published")
    list_filter = ("is_published", "batch", "course")
    search_fields = ("title", "notes_info")


@admin.register(mytask)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "batch", "posted_date", "due_date", "is_published")
    list_filter = ("is_published", "batch", "course")
    search_fields = ("title", "task_info")


@admin.register(submittedtask)
class SubmittedTaskAdmin(admin.ModelAdmin):
    list_display = ("title", "student", "task", "marks", "submitted_at")
    search_fields = ("title", "userid", "student__email")


@admin.register(softwarekit)
class SoftwareKitAdmin(admin.ModelAdmin):
    list_display = ("title", "posted_date", "download_link")






