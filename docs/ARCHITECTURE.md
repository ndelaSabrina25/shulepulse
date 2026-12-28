# ShulePulse Architecture

## Product decisions

- Product: multi-tenant school-management and academic-analytics SaaS for Kenya.
- Web and Android launch together.
- Android roles: school administrators and teachers.
- Subscription audiences: schools and individual teachers.
- School pricing: KES 300/month for one education section; KES 500/month for two or three sections.
- Sections: Primary (Grades 1–6), Junior Secondary (Grades 7–9), Senior Secondary (Grades 10–12).
- Payment channel: M-Pesa. Intended settlement bank: the owner's designated Equity Bank account, subject to merchant onboarding and settlement configuration.

## Application architecture

- Backend: Django + Django REST Framework.
- Database: PostgreSQL in hosted environments; SQLite only for local development.
- Web client: existing React + TypeScript + Vite application.
- Android client: Expo / React Native application using the same authenticated API and shared TypeScript API contracts where practical.
- Authentication: API-based user authentication with role and workspace membership checks.
- Tenancy: every school-owned academic record belongs to a Workspace. Teachers may belong to one or more school workspaces and may also have an individual teacher workspace. Every list, detail, create, update, delete, report and export operation must be scoped to the active workspace on the server.
- Roles: workspace owner, administrator and teacher. Permissions are enforced by the backend, not merely hidden in the user interface.

## Core modules

1. Accounts, workspaces, memberships and invitations.
2. Subscription plans, billing periods, invoices, payment attempts and payment reconciliation.
3. School profile, education sections, academic years, classes and streams.
4. Learners and guardian/contact records.
5. Teacher profiles, subject assignments and class assignments.
6. Subject catalogue and configurable grading scales.
7. Assessments, marks entry, moderation and result publication.
8. Academic analytics: class, stream, subject, learner and year-on-year performance.
9. Report cards, transcripts and PDF/Excel exports.
10. Attendance and parent communication (including SMS/notifications).
11. Parent/guardian access with limited access to their linked learner records.
12. Audit logs and administrative activity history.

## M-Pesa subscription payment flow

1. The authenticated user selects a plan and enters the payer's M-Pesa phone number.
2. The backend creates a pending invoice and payment-attempt record.
3. The backend initiates an M-Pesa Express (STK Push) request using server-side Daraja credentials.
4. The customer approves the prompt on their phone.
5. Safaricom sends the asynchronous result to a public HTTPS callback endpoint.
6. The backend validates and records the callback idempotently, reconciles the amount, currency, merchant reference and invoice, and only then activates or extends the subscription.
7. A scheduled reconciliation process checks pending/ambiguous payments; the UI never treats an STK initiation acknowledgement as proof of payment.

Secrets (consumer key, consumer secret, passkey and signing/configuration values) must be stored only in server-side environment secrets. Never commit them to GitHub or expose them to web/Android clients. Sandbox and production credentials must be separate.

The M-Pesa shortcode / PayBill / Till and settlement instructions must be obtained through the appropriate Safaricom merchant onboarding process. Settlement into the nominated Equity account must be confirmed with Safaricom/Equity before production launch; it is not assumed to happen automatically just because M-Pesa is selected.

## Android approach

Use Expo + React Native for a dedicated Android application. It will use the same Django API as the web client and support administrator and teacher roles. The first mobile release should focus on sign-in, workspace selection, learner lookup, mobile marks entry, assessment summaries and notifications. More complex school setup and reporting can remain available on the web initially.

## Delivery sequence and release gates

1. **Secure tenant foundation (next):** add workspace ownership to all academic data, migrate existing local/demo records safely, scope every API queryset and write path, and add cross-tenant access tests. Do not onboard real schools until this gate passes.
2. **Workspace and membership workflows:** school/teacher registration, invitations, role permissions, workspace switching and profile settings.
3. **Subscription foundation:** invoices, payment attempts, subscription lifecycle, renewal/expiry and plan entitlements.
4. **M-Pesa sandbox integration:** STK Push, secure callbacks, idempotency, reconciliation and failure handling. Production activation waits for merchant credentials and confirmed settlement setup.
5. **Academic workflows:** learner/class/subject management, assessment creation, marks entry, grading and analytics.
6. **Reports and communications:** report cards, exports, attendance and parent notifications.
7. **Android client:** administrator and teacher mobile workflows against the secured API.
8. **Production readiness:** automated tests, backups, monitoring, privacy/security review, deployment and Play Store preparation.

## Non-negotiable engineering rules

- Never trust a workspace ID supplied by a client without checking the user's active membership and role.
- Never query or mutate academic records across workspaces.
- Never activate a paid subscription from a browser redirect or an STK Push initiation response; rely on verified server-side payment evidence.
- Make payment callbacks idempotent and keep an immutable payment/audit trail.
- Keep API credentials and bank settlement details out of source code, Git history and client applications.
- Preserve data migrations and test tenant isolation before production onboarding.
