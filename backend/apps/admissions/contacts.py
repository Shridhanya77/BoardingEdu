"""Resolve the parent contact fields stored on an enquiry.

Callers that are not entitled to view_parent_contact_details must drop
email and phone before the value reaches a response, export, or email.
"""


def parent_contact_details(enquiry):
    name = ""
    email = ""
    phone = ""
    if enquiry.parent_profile_id:
        try:
            user = enquiry.parent_profile.user
        except Exception:
            user = None
        if user is not None:
            name = (user.get_full_name() or "").strip() or user.username or ""
            email = user.email or ""
            phone = user.phone or ""
    if (enquiry.guest_full_name or "").strip():
        name = enquiry.guest_full_name.strip()
    if (enquiry.guest_email or "").strip():
        email = enquiry.guest_email.strip()
    if (enquiry.guest_phone or "").strip():
        phone = enquiry.guest_phone.strip()
    return {"name": name, "email": email, "phone": phone}
