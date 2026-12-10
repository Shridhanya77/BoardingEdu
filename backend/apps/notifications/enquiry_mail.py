"""Enquiry notification copy.

School messages are built without parent email or phone parameters so those
values cannot be interpolated by accident. Subscribed schools read contact
details from the authenticated dashboard.
"""


def format_submitted(value):
    if value is None:
        return ""
    from django.utils import timezone

    local = timezone.localtime(value)
    return local.strftime("%d %b %Y, %H:%M %Z")


def parent_acknowledgement(*, parent_name, school_name, enquiry_code, submitted_at):
    name = parent_name or "Parent"
    subject = "Your Enquiry Has Been Successfully Submitted – BoardingEdu"
    body = (
        f"Dear {name},\n\n"
        f"Your enquiry has been submitted successfully.\n\n"
        f"School: {school_name}\n"
        f"Enquiry reference ID: {enquiry_code}\n"
        f"Submitted: {submitted_at}\n\n"
        "The school has been notified. They will contact you using the details you provided.\n\n"
        "Thank you,\n"
        "BoardingEdu Team"
    )
    return subject, "Your enquiry has been submitted", body


def school_notification(*, enquiry_code, parent_name, school_name, submitted_at, message, dashboard_url):
    subject = "New Parent Enquiry Received – BoardingEdu"
    body = (
        "Dear School Administrator,\n\n"
        "A parent has submitted an enquiry regarding your institution through BoardingEdu.\n\n"
        "Enquiry Details:\n"
        f"- Enquiry ID: {enquiry_code}\n"
        f"- Parent Name: {parent_name or 'Parent'}\n"
        f"- School Name: {school_name}\n"
        f"- Enquiry Date: {submitted_at}\n"
        f"- Message: {message or '—'}\n\n"
        "The parent's contact information is protected by BoardingEdu's subscription-based enquiry access system.\n\n"
        "To access the parent's phone number and email address, please log in to your School Admin Dashboard "
        "and check your subscription eligibility.\n\n"
        "If your organization has an eligible active subscription, you can view the complete parent contact "
        "information directly from your dashboard.\n\n"
        "If you do not currently have an eligible subscription, upgrade your plan to unlock parent contact details.\n\n"
        f"View Enquiry: {dashboard_url}\n\n"
        "Thank you,\n"
        "BoardingEdu Team"
    )
    return subject, "New parent enquiry received", body


def platform_notification(
    *,
    enquiry_code,
    parent_name,
    parent_email,
    parent_phone,
    school_name,
    message,
    submitted_at,
):
    subject = f"New parent enquiry – {school_name}"[:200]
    body = (
        "A parent submitted an enquiry on BoardingEdu.\n\n"
        f"Enquiry ID: {enquiry_code}\n"
        f"Parent name: {parent_name or '—'}\n"
        f"Parent email: {parent_email or '—'}\n"
        f"Parent phone: {parent_phone or '—'}\n"
        f"School: {school_name}\n"
        f"Submitted: {submitted_at}\n"
        f"Message: {message or '—'}\n"
    )
    return subject, "New parent enquiry", body
