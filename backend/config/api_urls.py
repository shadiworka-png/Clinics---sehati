"""Version 1 API routes."""

from django.urls import include, path

from apps.accounts import admin_views
from apps.billing import views as billing
from apps.booking import views as booking
from apps.core import views as core_views
from apps.directory import views as directory
from apps.facilities import views as fac
from apps.labs import views as labs
from apps.notifications import views as notifications
from apps.patients import views as pat
from apps.pharmacy import views as pharmacy
from apps.records import views as records
from apps.staff import views as staff

facility_routes = [
    path("", fac.FacilityDetail.as_view(), name="facility-detail"),
    path("resubmit/", fac.FacilityResubmit.as_view(), name="facility-resubmit"),
    path("licenses/", fac.LicenseListCreate.as_view(), name="facility-licenses"),
    path("licenses/<int:pk>/", fac.LicenseDownload.as_view(), name="facility-license"),
    path("services/", fac.ServiceListCreate.as_view(), name="facility-services"),
    path("services/<int:pk>/", fac.ServiceDetail.as_view(), name="facility-service"),
    path("staff/", staff.StaffListCreate.as_view(), name="facility-staff"),
    path("staff/<int:pk>/", staff.StaffRemove.as_view(), name="facility-staff-member"),
    path("doctors/", staff.DoctorList.as_view(), name="facility-doctors"),
    path("doctors/<int:pk>/", staff.DoctorDetail.as_view(), name="facility-doctor"),
    path("doctors/<int:pk>/hours/", staff.DoctorHours.as_view(), name="facility-doctor-hours"),
    path("patients/", pat.FacilityPatients.as_view(), name="facility-patients"),
    path("policy/", booking.FacilityPolicyView.as_view(), name="facility-policy"),
    path("queues/", booking.FacilityQueues.as_view(), name="facility-queues"),
    path("queues/<int:pk>/next/", booking.QueueNext.as_view(), name="queue-next"),
    *[
        path(
            f"queues/<int:pk>/{verb}/",
            booking.QueueSetStatus.as_view(status_value=value),
            name=f"queue-{verb}",
        )
        for verb, value in (("open", "open"), ("pause", "paused"), ("close", "closed"))
    ],
    path("sync/", booking.FacilitySync.as_view(), name="facility-sync"),
    path(
        "patients/<int:pid>/access/",
        records.DoctorRecordAccess.as_view(),
        name="doctor-record-access",
    ),
    path(
        "patients/<int:pid>/consent-request/",
        records.DoctorConsentRequest.as_view(),
        name="doctor-consent-request",
    ),
    path(
        "patients/<int:pid>/consent-request/verify/",
        records.DoctorConsentVerify.as_view(),
        name="doctor-consent-verify",
    ),
    path("patients/<int:pid>/record/", records.DoctorRecord.as_view(), name="doctor-record"),
    path("patients/<int:pid>/profile/", records.DoctorProfile.as_view(), name="doctor-profile"),
    path("patients/<int:pid>/visits/", records.DoctorVisits.as_view(), name="doctor-visits"),
    path(
        "patients/<int:pid>/visits/<int:vid>/",
        records.DoctorVisitDetail.as_view(),
        name="doctor-visit",
    ),
    path(
        "patients/<int:pid>/visits/<int:vid>/addenda/",
        records.DoctorAddenda.as_view(),
        name="doctor-visit-addenda",
    ),
    path(
        "patients/<int:pid>/attachments/",
        records.DoctorAttachments.as_view(),
        name="doctor-attachments",
    ),
    path(
        "patients/<int:pid>/attachments/<int:aid>/",
        records.DoctorAttachmentDownload.as_view(),
        name="doctor-attachment",
    ),
    path(
        "patients/<int:pid>/emergency-access/",
        records.DoctorEmergencyAccess.as_view(),
        name="doctor-emergency-access",
    ),
    path(
        "emergency-access/",
        records.FacilityEmergencyOutcomes.as_view(),
        name="facility-emergency-outcomes",
    ),
    path(
        "patients/<int:pid>/lab-orders/", labs.DoctorLabOrders.as_view(), name="doctor-lab-orders"
    ),
    path(
        "patients/<int:pid>/lab-orders/<int:oid>/cancel/",
        labs.DoctorLabOrderCancel.as_view(),
        name="doctor-lab-order-cancel",
    ),
    path(
        "patients/<int:pid>/lab-orders/<int:oid>/report/",
        labs.DoctorLabReport.as_view(),
        name="doctor-lab-report",
    ),
    path("lab-results/", labs.DoctorLabResults.as_view(), name="doctor-lab-results"),
    path("lab-offers/", labs.LabOffers.as_view(), name="lab-offers"),
    path("lab-offers/<int:pk>/", labs.LabOfferDetail.as_view(), name="lab-offer"),
    path("lab-orders/", labs.LabOrders.as_view(), name="lab-orders"),
    path("lab-orders/lookup/", labs.LabOrderLookup.as_view(), name="lab-order-lookup"),
    path("lab-orders/receive/", labs.LabOrderReceiveByCode.as_view(), name="lab-order-receive"),
    path("lab-orders/<int:oid>/", labs.LabOrderDetail.as_view(), name="lab-order"),
    *[
        path(
            f"lab-orders/<int:oid>/{verb}/",
            labs.LabOrderAction.as_view(action=action),
            name=f"lab-order-{verb}",
        )
        for verb, action in (
            ("receive", "receive"),
            ("sample-taken", "sample_taken"),
            ("start", "in_progress"),
            ("release", "release"),
        )
    ],
    path("lab-orders/<int:oid>/results/", labs.LabOrderResults.as_view(), name="lab-order-results"),
    path("lab-orders/<int:oid>/report/", labs.LabOrderReport.as_view(), name="lab-order-report"),
    path(
        "patients/<int:pid>/prescriptions/",
        pharmacy.DoctorPrescriptions.as_view(),
        name="doctor-prescriptions",
    ),
    path(
        "patients/<int:pid>/prescriptions/<int:rx>/cancel/",
        pharmacy.DoctorPrescriptionCancel.as_view(),
        name="doctor-prescription-cancel",
    ),
    path("stock/", pharmacy.Stock.as_view(), name="pharmacy-stock"),
    path("stock/upload/", pharmacy.StockUpload.as_view(), name="pharmacy-stock-upload"),
    path("prescriptions/lookup/", pharmacy.PharmacyLookup.as_view(), name="pharmacy-rx-lookup"),
    path("prescriptions/<int:rx>/", pharmacy.PharmacyPrescription.as_view(), name="pharmacy-rx"),
    path(
        "prescriptions/<int:rx>/dispense/",
        pharmacy.PharmacyDispense.as_view(),
        name="pharmacy-rx-dispense",
    ),
    path("dispenses/", pharmacy.PharmacyDispenses.as_view(), name="pharmacy-dispenses"),
    path("invoices/", billing.FacilityInvoices.as_view(), name="facility-invoices"),
    path("invoices/suggest/", billing.InvoiceSuggest.as_view(), name="facility-invoice-suggest"),
    path("invoices/<int:pk>/", billing.FacilityInvoiceDetail.as_view(), name="facility-invoice"),
    *[
        path(
            f"invoices/<int:pk>/{action}/",
            billing.InvoiceAction.as_view(action=action),
            name=f"facility-invoice-{action}",
        )
        for action in ("issue", "void", "pay", "refund")
    ],
    path("subscription/", billing.FacilitySubscription.as_view(), name="facility-subscription"),
    path("settlements/", billing.FacilitySettlements.as_view(), name="facility-settlements"),
    path("reports/summary/", billing.FacilityReport.as_view(), name="facility-report"),
    path(
        "reports/export/",
        billing.FacilityReport.as_view(export=True),
        name="facility-report-export",
    ),
    path("dashboard/", booking.FacilityDashboard.as_view(), name="facility-dashboard"),
    path("doctors/<int:pk>/queue/", booking.DoctorOwnQueue.as_view(), name="doctor-queue"),
    path("appointments/", booking.FacilityAppointments.as_view(), name="facility-appointments"),
    *[
        path(
            f"appointments/<int:pk>/{verb}/",
            booking.FacilityAppointmentAction.as_view(action=action),
            name=f"facility-appointment-{verb}",
        )
        for verb, action in (
            ("check-in", "check_in"),
            ("call", "call"),
            ("start", "start"),
            ("done", "done"),
            ("no-show", "no_show"),
            ("cancel", "cancel"),
        )
    ],
]

admin_routes = [
    path("emergency-access/", records.AdminEmergencyList.as_view(), name="admin-emergency"),
    path(
        "emergency-access/<int:pk>/review/",
        records.AdminEmergencyReview.as_view(),
        name="admin-emergency-review",
    ),
    path("lab-tests/", labs.AdminLabTestList.as_view(), name="admin-lab-tests"),
    path("lab-tests/<int:pk>/", labs.AdminLabTestDetail.as_view(), name="admin-lab-test"),
    path("drugs/", pharmacy.AdminDrugList.as_view(), name="admin-drugs"),
    path("drugs/<int:pk>/", pharmacy.AdminDrugDetail.as_view(), name="admin-drug"),
    path("plans/", billing.AdminPlans.as_view(), name="admin-plans"),
    path("plans/<int:pk>/", billing.AdminPlanDetail.as_view(), name="admin-plan"),
    path("subscriptions/", billing.AdminSubscriptions.as_view(), name="admin-subscriptions"),
    path("reports/summary/", billing.AdminReport.as_view(), name="admin-report"),
    path("reports/export/", billing.AdminReport.as_view(export=True), name="admin-report-export"),
    path("health-stats/", billing.AdminHealthStats.as_view(), name="admin-health-stats"),
    path(
        "commission-rules/", billing.AdminCommissionRules.as_view(), name="admin-commission-rules"
    ),
    path(
        "commission-rules/effective/",
        billing.AdminCommissionEffective.as_view(),
        name="admin-commission-effective",
    ),
    path(
        "commission-rules/<int:pk>/",
        billing.AdminCommissionRule.as_view(),
        name="admin-commission-rule",
    ),
    path(
        "commission-rules/<int:pk>/end/",
        billing.AdminCommissionRuleEnd.as_view(),
        name="admin-commission-rule-end",
    ),
    path(
        "settlements/overview/",
        billing.AdminSettlementOverview.as_view(),
        name="admin-settlement-overview",
    ),
    path("settlements/", billing.AdminSettlements.as_view(), name="admin-settlements"),
    path(
        "settlements/generate/",
        billing.AdminSettlementsGenerate.as_view(),
        name="admin-settlements-generate",
    ),
    path(
        "settlements/<int:pk>/payments/",
        billing.AdminSettlementPay.as_view(),
        name="admin-settlement-pay",
    ),
    path(
        "settlement-terms/<int:pk>/",
        billing.AdminSettlementTerms.as_view(),
        name="admin-settlement-terms",
    ),
    path(
        "reports/commissions/",
        billing.AdminCommissionReport.as_view(),
        name="admin-commission-report",
    ),
    path(
        "reports/commissions/export/",
        billing.AdminCommissionReport.as_view(export=True),
        name="admin-commission-export",
    ),
    path("icd10/", records.AdminIcd10List.as_view(), name="admin-icd10"),
    path("icd10/<int:pk>/", records.AdminIcd10Detail.as_view(), name="admin-icd10-code"),
    path("facilities/", fac.AdminFacilityList.as_view(), name="admin-facilities"),
    path("facilities/<int:pk>/", fac.AdminFacilityDetail.as_view(), name="admin-facility"),
    path(
        "facilities/<int:pk>/approve/",
        fac.AdminFacilityDecision.as_view(decision="approved"),
        name="admin-facility-approve",
    ),
    path(
        "facilities/<int:pk>/reject/",
        fac.AdminFacilityDecision.as_view(decision="rejected"),
        name="admin-facility-reject",
    ),
    path(
        "facilities/<int:pk>/request-info/",
        fac.AdminFacilityDecision.as_view(decision="info_requested"),
        name="admin-facility-request-info",
    ),
    path(
        "facilities/<int:facility_pk>/licenses/<int:pk>/",
        fac.AdminLicenseDownload.as_view(),
        name="admin-facility-license",
    ),
    path("users/", admin_views.AdminUserList.as_view(), name="admin-users"),
    path("users/<int:pk>/", admin_views.AdminUserActive.as_view(), name="admin-user"),
    path("stats/", fac.AdminStats.as_view(), name="admin-stats"),
    path("duplicates/", pat.AdminDuplicateList.as_view(), name="admin-duplicates"),
    path(
        "duplicates/<int:pk>/resolve/",
        pat.AdminDuplicateResolve.as_view(),
        name="admin-duplicate-resolve",
    ),
]

urlpatterns = [
    path("", include("apps.accounts.urls")),
    path("app/config/", core_views.AppConfigView.as_view(), name="app-config"),
    path("districts/", fac.DistrictList.as_view(), name="districts"),
    path("search/doctors/", directory.DoctorSearch.as_view(), name="search-doctors"),
    path("search/facilities/", directory.FacilitySearch.as_view(), name="search-facilities"),
    path(
        "public/facilities/<int:pk>/", directory.FacilityProfile.as_view(), name="public-facility"
    ),
    path("public/doctors/<int:pk>/", directory.DoctorProfile.as_view(), name="public-doctor"),
    path(
        "public/doctors/<int:pk>/slots/", booking.PublicDoctorSlots.as_view(), name="doctor-slots"
    ),
    path(
        "public/queues/<int:pk>/status/",
        booking.PublicQueueStatus.as_view(),
        name="public-queue-status",
    ),
    path("ws-ticket/", booking.WebSocketTicket.as_view(), name="ws-ticket"),
    path("appointments/", booking.AppointmentCreate.as_view(), name="appointments"),
    path("appointments/<int:pk>/", booking.AppointmentDetail.as_view(), name="appointment"),
    path(
        "appointments/<int:pk>/cancel/",
        booking.AppointmentCancel.as_view(),
        name="appointment-cancel",
    ),
    path("appointments/<int:pk>/live/", booking.AppointmentLive.as_view(), name="appointment-live"),
    path("me/devices/", notifications.MyDevices.as_view(), name="my-devices"),
    path("me/appointments/", booking.MyAppointments.as_view(), name="my-appointments"),
    path("specialties/", fac.SpecialtyList.as_view(), name="specialties"),
    path("icd10/", records.Icd10Search.as_view(), name="icd10"),
    path("lab-tests/", labs.LabTestSearch.as_view(), name="lab-tests"),
    path("me/lab-orders/", labs.MyLabOrders.as_view(), name="my-lab-orders"),
    path("me/lab-orders/<int:pk>/", labs.MyLabOrderDetail.as_view(), name="my-lab-order"),
    path("me/lab-orders/<int:pk>/labs/", labs.MyLabOrderLabs.as_view(), name="my-lab-order-labs"),
    path(
        "me/lab-orders/<int:pk>/choose-lab/",
        labs.MyLabOrderChoose.as_view(),
        name="my-lab-order-choose",
    ),
    path(
        "me/lab-orders/<int:pk>/cancel/",
        labs.MyLabOrderCancel.as_view(),
        name="my-lab-order-cancel",
    ),
    path("drugs/", pharmacy.DrugSearch.as_view(), name="drugs"),
    path("me/prescriptions/", pharmacy.MyPrescriptions.as_view(), name="my-prescriptions"),
    path(
        "me/prescriptions/<int:pk>/",
        pharmacy.MyPrescriptionDetail.as_view(),
        name="my-prescription",
    ),
    path(
        "me/prescriptions/<int:pk>/pharmacies/",
        pharmacy.MyPrescriptionPharmacies.as_view(),
        name="my-prescription-pharmacies",
    ),
    path(
        "me/prescription-templates/",
        pharmacy.MyTemplates.as_view(),
        name="my-prescription-templates",
    ),
    path(
        "me/prescription-templates/<int:pk>/",
        pharmacy.MyTemplateDetail.as_view(),
        name="my-prescription-template",
    ),
    path("me/invoices/", billing.MyInvoices.as_view(), name="my-invoices"),
    path("me/invoices/<int:pk>/", billing.MyInvoiceDetail.as_view(), name="my-invoice"),
    path("me/invoices/<int:pk>/pay/", billing.MyInvoicePay.as_view(), name="my-invoice-pay"),
    path(
        "payments/webhook/<str:provider>/",
        billing.PaymentWebhook.as_view(),
        name="payment-webhook",
    ),
    path(
        "payments/mock/<str:reference>/confirm/",
        billing.MockWalletConfirm.as_view(),
        name="payment-mock-confirm",
    ),
    path("me/patient/", pat.MyPatientProfile.as_view(), name="my-patient"),
    path("me/dependents/", pat.DependentListCreate.as_view(), name="my-dependents"),
    path("me/dependents/<int:pk>/", pat.DependentDetail.as_view(), name="my-dependent"),
    path("me/facilities/", fac.MyFacilities.as_view(), name="my-facilities"),
    path("me/visit-templates/", records.MyVisitTemplates.as_view(), name="my-visit-templates"),
    path(
        "me/visit-templates/<int:pk>/",
        records.MyVisitTemplateDetail.as_view(),
        name="my-visit-template",
    ),
    path("me/record/", records.MyRecord.as_view(), name="my-record"),
    path("me/record/attachments/", records.MyAttachments.as_view(), name="my-attachments"),
    path(
        "me/record/attachments/<int:pk>/",
        records.MyAttachmentDownload.as_view(),
        name="my-attachment",
    ),
    path("me/record/access-log/", records.MyAccessLog.as_view(), name="my-access-log"),
    path("me/consents/", records.MyConsents.as_view(), name="my-consents"),
    path(
        "me/consents/<int:pk>/revoke/", records.MyConsentRevoke.as_view(), name="my-consent-revoke"
    ),
    path("me/consent-requests/", records.MyConsentRequests.as_view(), name="my-consent-requests"),
    path(
        "me/consent-requests/<int:pk>/accept/",
        records.MyConsentRequestAnswer.as_view(accept=True),
        name="my-consent-request-accept",
    ),
    path(
        "me/consent-requests/<int:pk>/decline/",
        records.MyConsentRequestAnswer.as_view(accept=False),
        name="my-consent-request-decline",
    ),
    path("facilities/", fac.FacilityRegister.as_view(), name="facility-register"),
    path("facilities/<int:facility_pk>/", include(facility_routes)),
    path("admin/", include(admin_routes)),
]
