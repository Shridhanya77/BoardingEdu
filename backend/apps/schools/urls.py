from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    BoardViewSet,
    SchoolTypeViewSet,
    GradeViewSet,
    FacilityViewSet,
    SchoolViewSet,
    SchoolFacilityViewSet,
    SchoolGradeViewSet,
    SchoolFAQViewSet,
)
from .engagement_views import (
    SchoolEngagementView,
    SchoolEngagementManagementView,
    SchoolViewCountBaselineCorrectionView,
    PromotionReachView,
)
from .claim_views import (
    SchoolClaimAccountCreateView,
    MySchoolClaimsView,
    SchoolClaimAvailabilityView,
    SchoolClaimCodeVerifyView,
    SchoolClaimCreateView,
    SchoolClaimDocumentDownloadView,
    SchoolClaimDocumentUploadView,
    SchoolClaimEmailCodeView,
    SchoolClaimMobileCodeView,
    SchoolClaimReviewView,
    SchoolOwnershipReinstateView,
    SchoolOwnershipRevokeView,
    SchoolOwnershipSuspendView,
)

app_name = 'schools'

router = DefaultRouter()
router.register(r'boards',             BoardViewSet,          basename='board')
router.register(r'school-types',     SchoolTypeViewSet,    basename='schooltype')
router.register(r'grades',         GradeViewSet,        basename='grade')
router.register(r'facilities',       FacilityViewSet,     basename='facility')
router.register(r'schools',          SchoolViewSet,        basename='school')
router.register(r'school-facilities', SchoolFacilityViewSet, basename='schoolfacility')
router.register(r'school-grades',   SchoolGradeViewSet,   basename='schoolgrade')
router.register(r'faqs', SchoolFAQViewSet, basename='schoolfaq')

urlpatterns = [
    path(
        'claims/schools/<uuid:school_id>/register/',
        SchoolClaimAccountCreateView.as_view(),
        name='school-claim-account-create',
    ),
    path(
        'claims/schools/<uuid:school_id>/availability/',
        SchoolClaimAvailabilityView.as_view(),
        name='school-claim-availability',
    ),
    path(
        'claims/schools/<uuid:school_id>/',
        SchoolClaimCreateView.as_view(),
        name='school-claim-create',
    ),
    path('claims/mine/', MySchoolClaimsView.as_view(), name='my-school-claims'),
    path(
        'claims/<uuid:claim_id>/documents/',
        SchoolClaimDocumentUploadView.as_view(),
        name='school-claim-document-upload',
    ),
    path(
        'claims/<uuid:claim_id>/documents/<uuid:document_id>/file/',
        SchoolClaimDocumentDownloadView.as_view(),
        name='school-claim-document-download',
    ),
    path(
        'claims/<uuid:claim_id>/verification/email/request/',
        SchoolClaimEmailCodeView.as_view(),
        name='school-claim-email-code',
    ),
    path(
        'claims/<uuid:claim_id>/verification/mobile/request/',
        SchoolClaimMobileCodeView.as_view(),
        name='school-claim-mobile-code',
    ),
    path(
        'claims/<uuid:claim_id>/verification/<str:method>/',
        SchoolClaimCodeVerifyView.as_view(),
        name='school-claim-code-verify',
    ),
    path(
        'claims/<uuid:claim_id>/review/',
        SchoolClaimReviewView.as_view(),
        name='school-claim-review',
    ),
    path(
        'claims/ownership/<uuid:ownership_id>/revoke/',
        SchoolOwnershipRevokeView.as_view(),
        name='school-ownership-revoke',
    ),
    path(
        'claims/ownership/<uuid:ownership_id>/suspend/',
        SchoolOwnershipSuspendView.as_view(),
        name='school-ownership-suspend',
    ),
    path(
        'claims/ownership/<uuid:ownership_id>/reinstate/',
        SchoolOwnershipReinstateView.as_view(),
        name='school-ownership-reinstate',
    ),
    path(
        'engagement/management/',
        SchoolEngagementManagementView.as_view(),
        name='engagement-management',
    ),
    path(
        'engagement/management/<uuid:school_id>/baseline/',
        SchoolViewCountBaselineCorrectionView.as_view(),
        name='engagement-baseline-correction',
    ),
    path('engagement/', SchoolEngagementView.as_view(), name='school-engagement'),
    path(
        'engagement/promotion-reach/',
        PromotionReachView.as_view(),
        name='school-promotion-reach',
    ),
    path('', include(router.urls)),
]
