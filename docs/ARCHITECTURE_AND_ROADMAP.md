# ShulePulse product and technical architecture

## Confirmed product decisions

- Launch the web platform and Android application as coordinated products.
- Android app audiences: school administrators and teachers.
- Subscription audiences: schools and individual teachers.
- Subscription collection method: M-Pesa.
- School sections and monthly pricing:
  - Primary: Grades 1–6.
  - Junior Secondary: Grades 7–9.
  - Senior Secondary: Grades 10–12.
  - One selected section: KSh 300/month.
  - Two or three selected sections: KSh 500/month.
- Individual teacher pricing is a separate plan and must be confirmed before checkout is enabled.

## Product capabilities

### School administrator workspace
- Register and manage the school workspace and selected education sections.
- Manage staff accounts, roles, classes, streams, learners and subjects.
- Configure academic years, terms, assessments and grading scales.
- Review marks, class/subject summaries, learner progress and performance trends.
- Generate downloadable learner report forms and school-level reports.
- Manage subscription status and payment history.

### Teacher workspace
- Access only the school/classes assigned to the teacher.
- Enter and update assessment marks where permitted.
- View class lists, learner performance and relevant analytics.
- Generate permitted class and learner reports.
- Use the same account on the web and Android app.

### Android application
- Build with Expo and React Native, sharing the backend API with the web application.
- Support both administrators and teachers through role-based navigation and permissions.
- Prioritise mobile marks entry, learner lookup, class summaries and notifications.
- Do not create a separate mobile database of school records; the Django API remains the source of truth.

## Backend and tenant security

Django REST Framework and PostgreSQL are the intended production backend. Every school-owned academic record must be associated with a workspace. API querysets must be scoped to the authenticated user's active workspace memberships, and writes must validate that related learners, classes, subjects and assessments belong to that same workspace.

Before real schools or learner information are onboarded:
1. Add workspace ownership to academic models and migrate existing development data safely.
2. Enforce workspace-scoped querysets and object-level permissions on every academic endpoint.
3. Add separate owner, administrator and teacher permissions.
4. Add automated cross-workspace access tests.
5. Replace development-only authentication with secure token/session authentication suitable for web and Android.

The current prototype's academic endpoints are authenticated but are not yet fully tenant-isolated. Do not use it with real learner data until the above work is complete.

## M-Pesa subscription payment design

Use Safaricom Daraja STK Push for the customer payment request, subject to successful merchant onboarding and production credentials.

1. A signed-in workspace owner chooses a published subscription plan and enters the M-Pesa phone number.
2. The backend creates a pending payment record with a unique internal reference and expected amount.
3. The backend requests an STK Push using credentials held only in server environment variables.
4. The customer confirms the prompt on their phone.
5. Safaricom sends the asynchronous callback to a public HTTPS endpoint.
6. The backend validates the callback structure, matches the checkout/request reference, amount, currency and transaction identifiers, and records the result idempotently.
7. Only a verified successful payment activates or extends the subscription.
8. Failed, cancelled, timed-out or duplicate callbacks must never activate a subscription.
9. The payment provider's merchant settlement configuration must direct collections to the owner's designated Equity Bank account. This is configured with the provider/bank, not by exposing bank details in the application.

Required configuration will be supplied through server-side environment variables, never committed to Git:
- Daraja environment (sandbox or production)
- Consumer key and consumer secret
- Business short code / till or paybill identifier
- Lipa Na M-Pesa passkey
- Callback URL and any provider-required account/reference settings

Do not enable live checkout until Safaricom merchant onboarding, callback HTTPS hosting, credential setup, callback verification and end-to-end sandbox tests are complete. Do not trust a browser redirect or the phone prompt alone as proof of payment.

## Suggested delivery sequence

1. Complete tenant isolation and role-based access in Django.
2. Add secure API authentication for browser and Android clients.
3. Implement subscription checkout, pending payment records, Daraja STK Push and verified callbacks.
4. Build the Android app against the secured API.
5. Complete analytics, report forms, exports and parent-facing features.
6. Run security, privacy, backup, payment reconciliation and production deployment checks.

## Important implementation boundary

This document records the agreed architecture. It does not mean that Daraja credentials, merchant settlement, live payments, Android distribution or production hosting have already been configured.
