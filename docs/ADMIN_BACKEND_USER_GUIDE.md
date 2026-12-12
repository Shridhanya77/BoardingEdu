# Admin backend panel user guide

This guide explains the Django Admin backend at `/admin/`: how to navigate it, what each section manages, and how to complete common tasks. It is for the operational panel, not the separate Next.js staff or Super Admin dashboards.

The exact sections and buttons depend on your account's permissions. If a section or action described here is missing, ask a Super Admin to check your role and Django permissions rather than using another account.

## 1. Sign in and understand the home page

1. Open `/admin/` on the deployed backend.
2. Sign in with your Django Admin username and password. This is a separate session login from the website's JWT sign-in.
3. Use the home page cards and sidebar to navigate. The home page summarizes schools, verification, featured placements, popularity, reviews, new admission enquiries, and counselling requests. Selecting a card opens the related list or queue.
4. Start with the pending-school queue when reviewing new school applications. Review, popularity, and other home-page tables are shortcuts to the underlying records; they do not replace the dedicated admin screens.

## 2. General record-list steps

Most sections follow the same pattern:

1. Select an app section from the sidebar, then select the model or record type.
2. Use the search box and filters to narrow the list before editing. Check the school, status, date, and other identifying details.
3. Select a row to open its record. Related items may appear as inline rows on the same form.
4. Change only the fields needed for the task. Read-only fields provide context and cannot be edited from that screen.
5. Select **Save** (or the equivalent save button) and confirm the success message and updated record.

Bulk actions apply to every selected row, so review the selected records and action name before confirming. Prefer the normal edit form for sensitive decisions.

## 3. What each section manages

Names below describe the app groups and model records registered in Django Admin. A group can be hidden when your account does not have permission to view its records.

| Section | What it is for | Common records |
| --- | --- | --- |
| **Website Settings** | Manage website configuration and CMS-managed content. This group is restricted to Super Admins in the current code. | Site settings, branding, footer, pages and page sections, navigation, legal documents, media, SEO settings and school SEO overrides, redirects and URL templates, email templates, announcements, banners, managed text, institution categories, social profiles, content versions, and audit logs. |
| **Schools** | Maintain school listings, shared catalogues, review queues, and school promotion or popularity settings. | Schools; boards, school types, grades, facilities, and FAQs; school facilities, grades, photos, videos, and admission resources; verification events; profile/content change requests; featured promotions and packages; engagement and popularity records/configuration; view-count baselines and audit records. |
| **Admissions** | Work with parent/child records, enquiries, and counselling. | Children, admission enquiries, counselling requests, application status events, application documents, and application messages. Enquiries and counselling requests are separate queues. |
| **School Reviews** | View and moderate school reviews and inspect reports or moderation history. | Reviews, review reports, moderation events, and review-count audits. Approve/reject actions are reserved for Super Admins; staff access to reviews is read-only. |
| **Users** | Manage accounts and their role-specific profiles. | Users, parent profiles, school-admin profiles, and staff-admin profiles. A user's role, Django staff/superuser flags, and profile records are distinct pieces of access and account data. |
| **Geography** | Build the place hierarchy used by school listings. | Countries → states → cities → localities (called locations in the admin). Create parent locations before their children. |
| **Fees** | Configure academic years, terms, and school fee records. | Academic years, fee terms, fee structures, and fee items. |
| **Guides** | Manage public guide categories and articles. | Guide categories and guide articles. |
| **Blogs** | Manage editorial blog content and its supporting records. | Blog categories, posts, images, and subscriber records. Posts have draft/published/archived states and available publishing actions. |
| **Notifications** | Inspect outgoing email delivery and in-app parent notices. | Email delivery records are read-only; parent notifications can be inspected in their own list. |
| **Subscriptions** | Inspect subscription offerings and school billing records. | Subscription plans, school subscriptions, and subscription payments. |

### Important role and permission boundaries

- Staff Admin accounts receive a managed set of operational permissions. They can work on allowed school, catalogue, enquiry, guide, blog, and fee records, but this does not grant user/role administration or review moderation.
- Website Settings and review moderation are Super Admin-only in the current admin configuration.
- Django `is_superuser`, application `role`, and `is_staff` are separate fields. A role label alone does not imply every Django permission.
- School Admin records are scoped to the assigned school where the admin screen permits them. Platform staff are not limited to one school.
- Sensitive display-count and popularity controls have their own permissions and audit requirements. Use the detailed [Main Admin documentation](07_MAIN_ADMIN_DOCUMENTATION.md) before changing these settings.

## 4. Common tasks

### Review a school application

1. Open the **Pending school applications** card/queue on the admin home page, or open **Schools → School** and use the verification queue.
2. Open the school record and check its identity, location, contact information, profile details, and submitted materials.
3. If the school is ready, set its verification status to **Verified**. If it is not, set it to **Unverified** and provide a clear decision note where prompted.
4. Save the decision and check the resulting status. Verification changes are recorded in the verification history.

Verification and public visibility are separate: verification supports school-admin access, while the school's listing status controls whether it is public.

School profile or content changes submitted by a school administrator use separate change-request records and approval controls. Do not treat verification as approval of every later profile edit.

### Handle an admission enquiry

1. Open **Admissions → Admission enquiry**.
2. Filter for the queue/status you are handling, then open the correct enquiry.
3. Review the school, parent contact details, requested admission information, and existing follow-up history.
4. Update the status and follow-up details. Assign the enquiry to an eligible staff user when appropriate.
5. Save, then verify the updated status and assignee in the list.

Use **Counselling request** for counselling follow-up; it is not the same record or status pipeline as an admission enquiry.

### Moderate a review

1. Open **School Reviews → Review** and filter for pending reviews.
2. Read the review and check the associated school and any report information.
3. Select the appropriate review action, such as approve or reject, and confirm the result.
4. Verify the status and moderation history. Approved reviews can be public; rejected reviews remain hidden.

Only a Super Admin can approve or reject reviews. Staff can inspect reviews but do not have moderation actions.

### Publish website copy

1. Open **Website Settings → Managed text** and find the registered copy entry.
2. Edit the text while preserving supported placeholders shown for that entry.
3. Set its status to **Published** and save.
4. Check the page on the configured frontend. The CMS coverage guide explains which text groups are connected to the public site and how previews work: [CMS admin coverage](CMS_ADMIN_COVERAGE.md).

Only entries registered by the application are editable here; this is not a general-purpose editor for every label on the site.

### Edit email templates

1. Open **Website Settings → Email template** and select the email type to edit.
2. Update the subject, HTML message fragment, plain-text message, and sender/reply-to fields as needed. The available placeholders are shown on the record.
3. Keep the HTML as message content only. The shared BoardingEdu logo, responsive frame, action button, and support footer are applied automatically; OTP emails use the branded account-security layout.
4. For login, registration, password-reset, and email-change OTPs, keep `{otp_code}` and `{expiry_minutes}` in the plain-text content. Leave recipient override blank for authentication and password-reset templates.
5. Save as **Published** for delivery to use the changes. Draft or archived templates are not selected.

The template records cover OTP login/registration/reset/email-change, password-reset links and notices, parent/school/platform enquiry emails, account notices, and saved-search/admission alerts. Use the existing record for the message type rather than adding a new key.

### Create or update an admin account

1. Open **Users → User**. Create a user or open the intended account.
2. Set the correct application role and account status. Grant Django staff/superuser access only when the person's responsibilities require it.
3. For a School Admin, create or update the **School Admin Profile** and bind it to the correct school. The user record alone does not establish that school assignment.
4. For a Staff Admin, use the Staff Admin role and managed group; do not grant user-management or review-moderation permissions as a shortcut.
5. Save and confirm the account has only the required access.

User and permission administration should be performed by a Super Admin. Review the [Staff Admin documentation](06_STAFF_ADMIN_DOCUMENTATION.md) and [Main Admin documentation](07_MAIN_ADMIN_DOCUMENTATION.md) for role boundaries.

### Add a school and its supporting data

1. Create or confirm the country, state, city, and locality in **Geography**, following the parent-to-child order.
2. Add any missing shared records such as boards, school types, grades, or facilities in **Schools**.
3. Create or update the school record, then add its related facilities, grades, photos, videos, and fees.
4. Review the school listing and verification status before treating it as ready for public display or school-admin access.

Creating a school requires the model's add permission; the standard Staff Admin group can edit existing school records but does not have school-add permission. Ask a Super Admin if a new school record must be created.

### Review school view activity

1. Open **Schools → School view count audit**.
2. The live summary lists each school once, with its accepted unique view count, most recent view time, and actual total including any historical baseline. The summary refreshes every 10 seconds.
3. Select **History (count)** to view that school's recorded view timestamps, paginated in groups of 50. Visitor identities are intentionally not shown.
4. Use **Historical baseline corrections** only to correct imported opening counts, with supporting documentation.

Views are deduplicated per visitor, school, and UTC day. An admin-managed display value can differ from the actual total shown in the audit.

For fee setup, create or confirm the academic year and its fee terms before adding the school's fee structure and items. See [Main Admin documentation](07_MAIN_ADMIN_DOCUMENTATION.md) for data rules and advanced school-management workflows.

## 5. Safe operating habits

- Confirm the record identity before saving, especially when several schools or users have similar names.
- Use a decision note for verification or approval decisions when the screen asks for one.
- Avoid deleting operational, payment, moderation, or audit records unless a Super Admin has confirmed the need and the consequences.
- Do not edit historical audit records to correct current data; update the source record using its supported workflow.
- Application environment variables, hosting secrets, and database credentials are not managed in Django Admin.

## Related documentation

- [Staff Admin documentation](06_STAFF_ADMIN_DOCUMENTATION.md) — staff permissions and operational boundaries.
- [Main Admin documentation](07_MAIN_ADMIN_DOCUMENTATION.md) — detailed Super Admin model map and advanced workflows.
- [CMS admin coverage](CMS_ADMIN_COVERAGE.md) — CMS-managed fields and public-site wiring.
