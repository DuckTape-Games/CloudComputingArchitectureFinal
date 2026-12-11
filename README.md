# Contractor Time & Task Tracker

A single-service Flask portal for the CISY 5813 final project. Jinja2 serves the pages, Flask provides HTML and JSON routes, Firebase Authentication checks email/password credentials, and Firestore stores users, tasks, and time entries. Cloud Run serves the entire application over HTTPS.

## What works in the project

- Contractor and administrator roles read from Firestore user profiles. Users cannot choose their own role in a request.
- Server-side Firebase sign-in uses the Identity Toolkit REST API; Firebase Admin verifies the returned ID token before a session is created.
- Flask's signed session cookie is HTTP-only, SameSite=Lax, and Secure when `FLASK_ENV=production`.
- CSRF token checks protect all state-changing HTML and JSON routes.
- Contractors can read only their own time entries and can create, change, or delete only their own entries.
- A time entry task must belong to the signed-in contractor. The server assigns the contractor UID; it ignores any client-supplied identity field.
- Administrators can view all entries and create tasks for valid contractor profiles.
- Administrators can create contractor and administrator accounts; Firebase Authentication identities and Firestore role profiles are created server-side.
- Contractors can submit their assigned tasks for review; administrators can mark tasks under review as finished.
- Firestore is the only production storage implementation. `MemoryStore` exists only as a deterministic test adapter.

## Local setup

Requirements: Python 3.12 and a Firebase project with Email/Password sign-in enabled, Firestore in Native mode, and Firebase Authentication users/profiles prepared. ADC is used for Firestore through Firebase Admin SDK.

1. Create and activate a virtual environment.
2. Install packages with `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and fill in a Firebase web API key, Firebase project ID, and a long random `FLASK_SECRET_KEY`. Keep `.env` out of Git.
4. Authenticate Google Cloud ADC locally with `gcloud auth application-default login` and grant that identity Firestore access in the project.
5. Run `flask --app routes:create_app run --debug` after loading the environment, or use `python -c 'from routes import create_app; create_app().run()'`.

The `users` collection must contain one document per Firebase UID, with fields `name`, `email`, and `role` (`contractor` or `administrator`). Create the Firebase Authentication account first, then add the matching profile document. Roles are server-controlled data, not accepted from sign-up forms.

## Firestore collections

- `users/{firebase_uid}`: `name`, `email`, `role`
- `tasks/{task_id}`: `title`, `description`, `contractor_uid`, `status`, `created_at`
- `time_entries/{entry_id}`: `contractor_uid`, `task_id`, `hours`, `date_worked` (ISO date), `description`, `created_at`, `updated_at`

## Tests

Run `pytest -q`. Tests use `MemoryStore` and a stub sign-in service; they do not contact Firebase or Firestore. The deployed Firebase/Firestore flows still require cloud verification using the manual checklist in `docs/manual-test-checklist.md`.

## Deploy to Google Cloud Run

These steps create only the project services used by the app. Keep minimum instances at zero. Do not enable billing or accept charges beyond the free-trial terms without reviewing the billing screen.

1. In Google Cloud Console, create/select a project and link your free trial billing account. Note the project ID. If billing requires an unexpected upgrade or payment, stop and check the account terms before proceeding.
2. Enable Cloud Run, Cloud Build, Artifact Registry, Firestore, and Firebase Authentication APIs. Add the project to the Firebase Console if not already visible.
3. In Firebase Console, enable **Authentication → Sign-in method → Email/Password**. Create the Firestore database in **Native mode**, in a US region that matches Cloud Run.
4. Create Cloud Run's runtime service account (or use the service identity), grant it `roles/datastore.user` on the project, and attach it to the service. No service account key file is needed; ADC is supplied in Cloud Run.
5. Create a private GitHub repository and push this project to `main`. In Cloud Run, choose **Create service → Continuously deploy from a repository**, connect GitHub, choose `main`, and use the included Dockerfile.
6. Set region to `us-east1` (or another available US East region), CPU `1`, memory `512 MiB`, minimum instances `0`, maximum instances `2`, request-based billing, and allow unauthenticated invocation. Application pages and APIs still require Firebase-backed login. The `/healthz` endpoint is intentionally public for platform health checks.
7. Configure environment variables in Cloud Run: `FLASK_SECRET_KEY` (a generated, private random value), `FIREBASE_API_KEY`, `FIREBASE_PROJECT_ID`, `GOOGLE_CLOUD_PROJECT`, and `FLASK_ENV=production`. Do not paste secrets into GitHub. A Firebase web API key identifies the Firebase project; it is not a server credential, but keep deployment configuration out of repository settings where possible.
8. Deploy, open the HTTPS URL, and complete the deployed smoke tests. Keep the service running until grading. Cloud Run's **Metrics** view should show request count, latency, and errors after exercising the app.

### Continuous deployment

The assignment specifies Cloud Run's repository wizard. In the Cloud Run service, open **Edit continuous deployment** or create through the repository wizard, authorize GitHub, select the private repo and `main` branch, and let Cloud Build create the trigger. Confirm with one ordinary commit and verify the revision changes. Never commit `.env` or credentials.

## Initial account/data setup

For each demo user, create an account in Firebase Authentication using an instructor-approved password shared securely outside GitHub. Record the generated UID, then create a matching `users/{uid}` Firestore document. Create two contractor profiles and one administrator profile. The administrator can add several tasks from the dashboard. Contractors can then log sample hours. Do not put demonstration passwords into the code or repository. This procedure is intentionally manual so no admin password or credential is required by a repository script.

## Operational and security notes

- The primary risk addressed is OWASP API1:2023 Broken Object Level Authorization. Every entry lookup is followed by an ownership comparison, and contractor task IDs are checked against the authenticated profile before writes.
- Cloud Run invocation is public so graders can reach the service, but protected routes use application authentication. HTTPS is provided by Cloud Run.
- Firestore server SDK bypasses Firestore client security rules. Therefore all authorization checks must remain in Flask routes/services.
- Session cookies use Flask's signed cookie session. The cookie contains a UID and CSRF token, not Firebase refresh credentials. Keep the Flask secret stable and private across instances.
- This is a course proof of concept. Production deployment should add stricter account lifecycle controls, audit logs, rate limiting, alerting, recovery flows, and managed secret storage.

## Documentation and AI disclosure

The app and README were prepared with ChatGPT assistance for architecture, implementation, and test authoring. The student remains responsible for reviewing, understanding, verifying, and disclosing all generated work per the syllabus policy.

See `docs/architecture.md`, `docs/report-draft.md`, and `docs/manual-test-checklist.md` for the other deliverable drafts.

## References

- Google Cloud Run documentation: https://cloud.google.com/run/docs
- Firebase Authentication REST API: https://firebase.google.com/docs/reference/rest/auth
- Firebase Admin SDK for Python: https://firebase.google.com/docs/admin/setup
- Google Cloud Firestore Python client: https://cloud.google.com/python/docs/reference/firestore/latest
- OWASP API Security Top 10 2023, API1 Broken Object Level Authorization: https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/

### Multiple contractors and finished tasks

Tasks now store assignments in a `contractor_uids` array. The app continues to read legacy tasks that have a single `contractor_uid`, so existing Firestore task documents do not need a manual migration. When an administrator edits an old task's assignments, it is saved using the new array field. Use Ctrl-click (Windows/Linux) or Command-click (macOS) to select multiple people in the assignment controls. Finished tasks are separated into a collapsible Finished tasks section; administrators can reopen them to Open. Contractors see finished tasks in their own collapsed section.
