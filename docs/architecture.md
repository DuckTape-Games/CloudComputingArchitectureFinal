# Architecture diagram specification

Adapt this specification in Whimsical after the actual Cloud Run project and service names are known.

## Nodes

1. **Contractor browser** and **Administrator browser** (users are represented separately but share the same entry point).
2. **Cloud Run service: `contractor-portal`** (use the real service name and project ID after deployment). Inside the service box, show Python 3.12, Flask + Gunicorn, Jinja2 frontend rendering, and JSON backend API.
3. **Firebase Authentication** (email/password sign-in and ID token verification performed server-side).
4. **Firestore Native mode** (collections: `users`, `tasks`, `time_entries`).
5. **GitHub private repository (`main`)** connected to the Cloud Run built-in continuous deployment wizard; Cloud Build trigger/revision publication can be shown as the delivery arrow.
6. **Cloud Run Metrics** linked to the service, showing request count, latency, and error rate.

## Connectors and labels

- Contractor/Admin browsers → Cloud Run: `HTTPS; HTML forms and session cookie`.
- Cloud Run → Firebase Authentication: `email/password REST sign-in; Admin SDK ID token verification`.
- Cloud Run → Firestore: `ADC runtime identity; users/tasks/time_entries reads and writes`.
- GitHub `main` → Cloud Run deployment pipeline: `push triggers build and revision deployment`.
- Cloud Run → Cloud Run Metrics: `request count, latency, errors`.

Add a note at the Cloud Run boundary: public invocation allows the grader to reach HTTPS endpoints; Flask login, role checks, CSRF, and object ownership checks gate application data and writes. Add actual project ID, region, service name, and URL only after deployment. Export the adapted Whimsical diagram as an image/PDF for submission.
