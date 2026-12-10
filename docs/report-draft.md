# Secure Contractor Time & Task Tracker

## Scenario and application choice

The project addresses a mid-size company's reliance on emailed spreadsheets for contractor status and time reporting. Spreadsheets move data slowly and provide weak control over who can view or change records. I selected Option A, Contractor Time & Task Tracker. Contractors can view assigned tasks and maintain time entries, while administrators can review organization-wide time and assign tasks. Time entries are the core record and support create, read, update, and delete operations.

## Architecture decisions

The application is a single Python Flask service on Google Cloud Run. Flask serves Jinja2 pages and JSON API endpoints from the same service, which keeps the proof of concept small and avoids a separate frontend deployment. Gunicorn runs the production process. Firebase Authentication provides email/password identity, and the server uses Firebase's sign-in REST endpoint followed by Firebase Admin ID token verification. The server creates a signed, HTTP-only session cookie after it verifies that the Firebase UID has a portal profile.

Firestore Native mode stores three collections: `users`, `tasks`, and `time_entries`. Firestore is accessed through the Cloud Run runtime identity and Application Default Credentials, so the application does not need a downloaded service account key. GitHub is the source repository, and Cloud Run's built-in continuous deployment builds and deploys revisions from `main`. Cloud Run's built-in Metrics view provides request count, latency, and error rate without adding a separate monitoring service.

## Security

The most relevant risk is OWASP API1:2023 Broken Object Level Authorization. A contractor might alter an entry ID in a request to read or modify another contractor's entry. The app scopes list queries to the current UID and verifies ownership again after loading an individual entry before returning, editing, or deleting it. For create and update operations, the server sets the contractor UID from the authenticated session and confirms the selected task belongs to that contractor. A client cannot pass a UID or role to claim another identity or administrator access.

All application routes other than the health endpoint require a valid server-side session where appropriate. Role checks restrict task assignment and organization-wide views to administrators. State-changing requests require a CSRF token. Input validation rejects missing task IDs, invalid dates, descriptions outside allowed lengths, and hours outside the range greater than zero through 24. Secrets are environment configuration, excluded from Git. Cloud Run serves HTTPS, and production cookies are Secure, HTTP-only, and SameSite=Lax. The Firestore server SDK bypasses client security rules, so the Flask authorization checks are essential and must be preserved.

## Production scale

At production scale, I would add audit events for every time-entry change, rate limiting and abuse monitoring, a managed secret store, stronger role administration and account recovery workflows, automated backup/retention policies, and alerts for elevated error rates or unusual access. I would also review indexes and data-retention needs, test concurrency and failure cases, and conduct a security review before placing real contractor data in the system.

## AI disclosure

ChatGPT was used to help plan the architecture, generate and revise application code, prepare test cases, and draft documentation. I reviewed the output and remain responsible for understanding, testing, correcting, and explaining the submitted work. Local test results and cloud deployment evidence must reflect tests actually performed by me.

## Deployment status

This draft describes the intended architecture. Replace this section with the actual Google Cloud project, Cloud Run service, region, public URL, deployment date, Firebase configuration, real test results, and monitoring evidence only after those items are completed. Do not submit this as evidence of a deployment that has not happened.
