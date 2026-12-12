from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

app_name = "accounts"

urlpatterns = [
    path("auth/otp/request/", views.OTPRequestView.as_view(), name="otp-request"),
    path("auth/otp/verify/", views.OTPVerifyView.as_view(), name="otp-verify"),
    path("auth/2fa/setup/", views.TOTPSetupView.as_view(), name="2fa-setup"),
    path("auth/2fa/verify/", views.TOTPVerifyView.as_view(), name="2fa-verify"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("me/", views.MeView.as_view(), name="me"),
    path("me/deletion-request/", views.DeletionRequestView.as_view(), name="me-deletion-request"),
    path("me/terms/", views.AcceptTermsView.as_view(), name="me-terms"),
    path("me/record-consent/", views.AcceptRecordConsentView.as_view(), name="me-record-consent"),
    path("legal/", views.LegalView.as_view(), name="legal"),
]
