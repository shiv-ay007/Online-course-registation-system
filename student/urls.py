from django.urls import path

from . import views

app_name = "student"

urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
    path("courses/", views.course_catalog, name="courses"),
    path("course/<slug:slug>/", views.course_detail, name="course_detail"),
    path("course/<slug:slug>/purchase/", views.purchase_course, name="purchase_course"),
    path("course/<slug:slug>/verify-payment/", views.verify_payment, name="verify_payment"),
    path("my-learning/", views.my_learning, name="my_learning"),
    path("lectures/", views.lectures, name="lectures"),
    path("lecturecat/", views.lecturecat, name="lecturecat"),
    path("enotes/", views.enotes, name="enotes"),
    path("profile/", views.profile, name="profile"),
    path("category/", views.mycategory, name="categories"),
    path("signout/", views.signout, name="signout"),
    path("softwarekit/", views.software, name="softwarekit"),
    path("task/", views.task, name="tasks"),
    path("task/<int:task_id>/submit/", views.tsubmitted, name="task_submit"),
    path("tsubmitted/", views.tsubmitted, name="tsubmitted"),
    path("python/", views.python, name="python"),
    path("bootstrap/", views.bootstrap, name="bootstrap"),
    path("java/", views.java, name="java"),
    path("csharp/", views.csharp, name="csharp"),
    path("clanguage/", views.clanguage, name="clanguage"),
    path("php/", views.php, name="php"),
]
