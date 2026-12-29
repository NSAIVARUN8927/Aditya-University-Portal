# Aditya University Portal (Demo MVP)

A local Flask + SQLite demonstration app with four role-based portals, certificate request routing, HOD approval/rejection, Certificate Office PDF upload/issuance, applicant download, verification numbers, notifications, leave requests, and a basic admin account-creation screen.

## Run on Windows
1. Install Python 3.10+ from https://www.python.org/downloads/ and enable **Add Python to PATH**.
2. Extract this ZIP.
3. Open Command Prompt inside the `aditya_university_portal` folder.
4. Run:

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

5. Open http://127.0.0.1:5000

## Demo accounts

| Portal | Username | Password |
|---|---|---|
| Student | student01 | student123 |
| Professor | prof01 | prof123 |
| HOD (CSE) | hodcse | hod123 |
| HOD (ECE) | hodece | hod123 |
| HOD (IT) | hodit | hod123 |
| Certificate Office | office01 | office123 |
| Administrator | admin | admin123 |

Select the matching portal on the login screen. Demo data is fictional.

## Certificate workflow
Student/Professor submits → department HOD approves or rejects → approved applications appear in Certificate Office → office uploads an authorized signed PDF and marks it ready → applicant downloads → verification number can be checked at `/verify`.

## Important limitations
This is a functional **starter/demo MVP**, not a production-ready university system. It does not yet implement a complete student/faculty management suite, timetable editor, real attendance/marks entry screens, fee gateway, email/SMS delivery, QR image generation, university SSO, production-grade password reset, fine-grained admin controls, or an official certificate signing service. The attendance, marks and fee sample records are seeded for demonstration. Use fictional data only.

Before any real deployment: change `APP_SECRET`, disable Flask debug mode, use HTTPS, add CSRF protection and rate limiting, configure secure production hosting/database/backups, review privacy and retention requirements, add comprehensive audit and authorization tests, and obtain official university approval for branding, seals, signatures, and certificate issuance. Do not upload real personal data to this demo.

## Automatic certificate templates
When a HOD approves an application, it appears in the Certificate Office queue. In the Office portal, choose **Auto-generate / Issue** and leave the PDF upload field empty. The system creates an A4 PDF based on the selected certificate type and includes the applicant's profile details, application purpose, application ID, issue date, verification number, QR code and authorized-signatory/seal placeholders. Each certificate type has its own wording. If the office uploads an authorized signed PDF instead, that PDF is used instead of the generated draft.

**Important:** Automatically generated PDFs are marked **DEMO / NOT OFFICIAL**. They are demonstration templates and must be checked against university rules and records, then signed/sealed by an authorized university officer before real-world use. Do not treat generated demo certificates as official documents.

Additional packages for PDF and QR generation are included in `requirements.txt` (`reportlab` and `qrcode[pil]`).

## Automatic certificate generation (updated)

After a certificate application is approved by the department HOD, the Certificate Office can generate a type-specific PDF directly from the applicant's profile and application purpose. PDF upload is no longer part of the normal processing screen.

1. Sign in to the Certificate Office portal.
2. Select **Generate & Preview** to create a draft PDF.
3. Open the preview and verify the applicant, certificate type, purpose and available profile details.
4. Use **Regenerate Draft** if any source information has been corrected and a fresh draft is needed.
5. Select **Approve & Issue** only after the authorized office has verified the details. The issued PDF then becomes available to the applicant.

Generated PDFs are clearly marked **DEMO / NOT OFFICIAL** and include a verification number and QR verification link. The demonstration app does not create an official university seal or signature. The Certificate Office remains responsible for verifying facts and authorizing issue. Missing or unverified source information must not be treated as established fact.

The application workflow remains: Applicant submission → HOD approval → Certificate Office processing → generated draft preview → authorized issue → applicant download.

## Student portal modules
The Student role now has separate protected pages in the left navigation:
- Dashboard
- Attendance (subject-wise attended classes and percentage)
- Marks & Grades (published assessment marks)
- My Profile (editable name, email and mobile; academic identifiers are read-only)
- Timetable (department/section schedule, when published by the university)
- Fee Details (recorded total, paid and balance values)
- Receipts (recorded payment entries; this demo does not process payments)
- Certificates (application status and download after office issuance)

All student pages query records using the logged-in student's user ID. Empty states are shown where timetable, marks or payment records have not been entered. Demo records are not official university records.
