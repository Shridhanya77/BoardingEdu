from django.conf import settings


def public_school_url(school):
    from apps.website.services import school_profile_path_for_school

    path = school_profile_path_for_school(school)
    return f"{settings.PUBLIC_FRONTEND_URL}{path}"
