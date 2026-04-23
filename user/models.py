from django.db import models
from django.template.defaultfilters import slugify
from django.utils import timezone


class batch(models.Model):
    batchname = models.CharField(max_length=50, null=True)

    def __str__(self):
        return self.batchname or "Batch"


class tblcontact(models.Model):
    name = models.CharField(max_length=100, null=True)
    email = models.EmailField(max_length=100, null=True)
    mobile = models.CharField(max_length=20, null=True)
    message = models.TextField(null=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True)

    def __str__(self):
        return self.name or "Contact query"


class tblgallery(models.Model):
    title = models.CharField(max_length=50, null=True)
    picture = models.ImageField(upload_to="gallery/", null=True, blank=True)

    def __str__(self):
        return self.title or "Gallery item"


class tblregister(models.Model):
    name = models.CharField(max_length=100, null=True)
    email = models.EmailField(max_length=100, primary_key=True)
    mobile = models.CharField(max_length=20, null=True)
    password = models.CharField(max_length=255, null=True)
    picture = models.ImageField(upload_to="userpic/", blank=True, null=True)
    batch = models.ForeignKey(batch, on_delete=models.SET_NULL, null=True, blank=True)
    address = models.TextField(null=True, blank=True)
    regdate = models.DateTimeField(default=timezone.now, null=True, blank=True)
    generated_password_sent_at = models.DateTimeField(null=True, blank=True)
    reset_otp = models.CharField(max_length=6, null=True, blank=True)
    reset_otp_created_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.name or 'Student'} ({self.email})"


class category(models.Model):
    title = models.CharField(max_length=50, null=True)
    picture = models.ImageField(upload_to="category/", null=True, blank=True)
    batch_name = models.ForeignKey(batch, on_delete=models.CASCADE, related_name="categories")
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.title or "Category"


class Course(models.Model):
    title = models.CharField(max_length=150)
    slug = models.SlugField(unique=True, blank=True)
    summary = models.CharField(max_length=255, blank=True)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    thumbnail = models.ImageField(upload_to="courses/", blank=True, null=True)
    category = models.ForeignKey(
        category, on_delete=models.SET_NULL, null=True, blank=True, related_name="courses"
    )
    batch = models.ForeignKey(
        batch, on_delete=models.SET_NULL, null=True, blank=True, related_name="courses"
    )
    features = models.TextField(blank=True, help_text="Write one feature per line.")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Enrollment(models.Model):
    PAYMENT_STATUS = [
        ("pending", "Pending"),
        ("paid", "Paid"),
        ("failed", "Failed"),
    ]

    student = models.ForeignKey(tblregister, on_delete=models.CASCADE, related_name="enrollments")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="enrollments")
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS, default="pending")
    gateway_order_id = models.CharField(max_length=100, blank=True)
    gateway_payment_id = models.CharField(max_length=100, blank=True)
    gateway_signature = models.CharField(max_length=255, blank=True)
    purchased_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("student", "course")

    def __str__(self):
        return f"{self.student.email} - {self.course.title}"


class softwarekit(models.Model):
    title = models.CharField(max_length=100, null=True)
    software_info = models.TextField(null=True)
    thumbnail = models.ImageField(upload_to="softwarethumb/", null=True, blank=True)
    download_link = models.CharField(max_length=200, null=True, blank=True)
    posted_date = models.DateField(null=True, blank=True)

    def __str__(self):
        return self.title or "Software kit"


class mylecture(models.Model):
    title = models.CharField(max_length=300, null=True)
    video_info = models.TextField(null=True, blank=True)
    vlink = models.CharField(max_length=300, null=True, blank=True)
    video_file = models.FileField(upload_to="lectures/", null=True, blank=True)
    batch = models.ForeignKey(batch, on_delete=models.CASCADE, null=True, blank=True)
    category = models.ForeignKey(category, on_delete=models.CASCADE, null=True, blank=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, null=True, blank=True, related_name="lectures")
    posted_date = models.DateField(null=True, blank=True)
    is_published = models.BooleanField(default=True)

    def __str__(self):
        return self.title or "Lecture"


class notes(models.Model):
    title = models.CharField(max_length=200, null=True)
    notes_info = models.TextField(null=True, blank=True)
    batch = models.ForeignKey(batch, on_delete=models.CASCADE, null=True, blank=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, null=True, blank=True, related_name="notes")
    posted_date = models.DateField(null=True, blank=True)
    notesfile = models.FileField(upload_to="notes/", null=True, blank=True)
    is_published = models.BooleanField(default=True)

    def __str__(self):
        return self.title or "Notes"


class mytask(models.Model):
    title = models.CharField(max_length=200, null=True)
    task_info = models.TextField(null=True, blank=True)
    batch = models.ForeignKey(batch, on_delete=models.CASCADE, null=True, blank=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, null=True, blank=True, related_name="tasks")
    taskfile = models.FileField(upload_to="task/", null=True, blank=True)
    posted_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    is_published = models.BooleanField(default=True)

    def __str__(self):
        return self.title or "Task"


class submittedtask(models.Model):
    userid = models.CharField(max_length=50, null=True, blank=True)
    tid = models.IntegerField(null=True, blank=True)
    task = models.ForeignKey(mytask, on_delete=models.CASCADE, null=True, blank=True, related_name="submissions")
    student = models.ForeignKey(
        tblregister, on_delete=models.CASCADE, null=True, blank=True, related_name="task_submissions"
    )
    title = models.CharField(max_length=50, null=True, blank=True)
    upload_task = models.FileField(upload_to="submitted/", null=True, blank=True)
    marks = models.IntegerField(null=True, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True, null=True)

    def __str__(self):
        return f"{self.title or 'Submission'} - {self.userid or self.student_id or ''}"

