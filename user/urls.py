from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="home"),
    path("index/", views.index, name="index"),
    path("aboutus/", views.about, name="about"),
    path("team/", views.team, name="team"),
    path("gallery/", views.gallery, name="gallery"),
    path("services/", views.services, name="services"),
    path("courses/", views.courses, name="courses"),
    path("courses/<slug:slug>/", views.course_detail_public, name="course_detail"),
    path("courses/<slug:slug>/paypal/create-order/", views.create_paypal_checkout_order, name="paypal_create_order"),
    path("courses/<slug:slug>/paypal/capture-order/", views.capture_paypal_checkout_order, name="paypal_capture_order"),
    path("login/", views.login, name="login"),
    path("register/", views.register, name="register"),
    path("forgot-password/", views.forgot_password, name="forgot_password"),
    path("verify-otp/", views.verify_otp, name="verify_otp"),
    path("reset-password/", views.reset_password, name="reset_password"),
    path("logout/", views.logout, name="logout"),
    path("contact/", views.contact, name="contact"),
]
