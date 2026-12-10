# Deployed manual test checklist

Run these checks against the real Cloud Run URL after creating Firebase users and Firestore profiles. Record the date and actual result; do not mark unchecked items as passed.

- [ ] Open the public HTTPS login page; confirm certificate and page load.
- [ ] Log in with a valid contractor email/password.
- [ ] Try an invalid password; confirm access is denied and no session starts.
- [ ] Log out; confirm dashboard redirects to login.
- [ ] Without a session, open `/dashboard` and request `/api/entries`; confirm page redirects and API returns 401.
- [ ] As contractor A, view assigned tasks and existing time entries.
- [ ] Create a valid time entry against an assigned task; confirm it appears on dashboard.
- [ ] Refresh or sign out/in; confirm entry persisted in Firestore.
- [ ] Edit entry and confirm values and total hours update.
- [ ] Delete entry and confirm it disappears.
- [ ] Submit missing fields, malformed date, nonnumeric hours, 0 hours, negative hours, and more than 24 hours; confirm rejection.
- [ ] Try a task assigned to contractor B; confirm 403/rejection.
- [ ] As contractor A, try GET/PUT/DELETE on contractor B's known entry ID via API; confirm 403 and confirm B's record is unchanged.
- [ ] As contractor A, request admin task creation; confirm 403.
- [ ] As administrator, confirm all contractors' entries and totals are visible.
- [ ] As administrator, assign a new task to contractor A; confirm the contractor sees it.
- [ ] Check Cloud Run Metrics for request count, latency, and error rate after exercising routes; save genuine screenshots.
- [ ] Push a normal commit to GitHub `main`; confirm Cloud Run produces a new revision.
