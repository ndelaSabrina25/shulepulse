# ShulePulse SaaS Platform Architecture

## Product direction

ShulePulse is a multi-tenant school intelligence platform for:
- Schools subscribing to a managed school workspace.
- Individual teachers subscribing to a personal teaching workspace.
- A platform operations team managing tenants, plans, billing and support.

Web and Android are first-class clients. They use the same versioned Django REST API and the same authorization rules. The platform must never rely on frontend hiding as a security boundary.

## Core architecture

- Web: existing React + TypeScript + Vite application, made responsive and installable as a PWA.
- Android: package the responsive React application with Capacitor for the first Android release. Keep API contracts mobile-friendly so a native client can be introduced later without changing business rules.
- API: Django REST Framework, versioned under /api/v1/.
- Database: PostgreSQL in staging and production; SQLite remains for local development only.
- Payments: provider abstraction, beginning with M-Pesa Daraja after business credentials and callback URLs are available.
- Background work: asynchronous jobs for payment reconciliation, subscription expiry, reminders and report generation when operational hosting is selected.
- File storage: private object storage for exports and uploaded documents; never expose learner files through public URLs.

## Tenant and workspace model

Use a shared-database, shared-schema tenancy model with explicit workspace ownership on every tenant-owned record.

### Workspace
A workspace is the security and billing boundary.
- type: SCHOOL or PERSONAL.
- name, slug, status, timezone, created_at.
- A SCHOOL workspace belongs to one school organization.
- A PERSONAL workspace belongs to an individual teacher.

### School
A school profile belongs one-to-one to a SCHOOL workspace and stores institution details such as name, registration identifier, contacts and address.

### Membership
A user can belong to multiple workspaces.
- user, workspace, role, status, joined_at.
- School roles: OWNER, SCHOOL_ADMIN, TEACHER, FINANCE, READ_ONLY.
- Personal workspace owner: TEACHER.
- Membership permissions are checked server-side on every request.

### Subscription
A subscription belongs to a workspace, not directly to a browser or device.
- plan, status, billing_interval, start_at, current_period_start, current_period_end, trial_end, cancel_at_period_end.
- Payment attempts and provider transactions are separate immutable records.
- Subscription status and feature entitlements are enforced by the API.
- Never store card or mobile-money PIN credentials.

### Tenant-owned academic records
SchoolClass, Student, Subject, GradingScale, GradeBand, Assessment and AssessmentResult must be scoped to a workspace. A record must not be readable, writable, searchable, exportable or inferable across workspaces.

For a personal teacher workspace, enable only teacher-appropriate features. Learner data entered into a personal workspace must be owned and controlled by that teacher and must not silently become part of a school's records.

## Authentication and authorization

- Replace the current development-only Basic Authentication flow before public launch with secure token/session authentication suitable for browsers and Android.
- Support account registration, email verification, password reset and optional multi-factor authentication.
- Users select an active workspace after login if they have more than one.
- The API derives workspace access from the authenticated user's active membership; clients cannot choose arbitrary workspace IDs to bypass authorization.
- Platform super-administrator access is separate from school membership and must be audited.
- Enforce least privilege and record sensitive administrative actions in an audit log.

## Subscription and entitlement lifecycle

1. A school owner or teacher creates an account.
2. They create or join the appropriate workspace.
3. They select a plan and billing interval.
4. The payment provider confirms payment through a verified server-to-server callback.
5. The backend activates or renews the subscription idempotently.
6. Entitlements determine enabled modules, learner limits, staff seats and storage limits.
7. The system sends renewal and expiry reminders.
8. On expiry, apply a documented grace period and read-only/export policy; do not delete customer data automatically.

The initial plan catalogue should be configurable in the platform admin. Prices, learner limits and feature access must not be hard-coded in the frontend.

## API boundaries

Initial domains:
- identity: registration, login, logout, password reset, profile.
- workspaces: create, list, switch, invite, membership and roles.
- schools: institution profile and settings.
- academics: classes, streams, learners, subjects, grading, assessments and results.
- analytics: rankings, subject analysis and learner insights.
- billing: plans, subscriptions, invoices, payment attempts and provider callbacks.
- platform_admin: tenant oversight, support and audit trails.

Use explicit serializers, permission classes and tenant-scoped querysets. Add tests that prove cross-workspace reads and writes are denied for every tenant-owned resource.

## Android and web delivery

- Maintain one API contract for both clients.
- Make the web application mobile-responsive and usable on low-bandwidth connections.
- Add PWA manifest, icons, install prompt and safe offline behavior for non-sensitive shell assets.
- Use Capacitor to produce the initial Android package, with secure token storage and deep links.
- Do not cache sensitive learner records or marks in public/shared device storage.
- Publish to Google Play only after production HTTPS, privacy policy, data safety disclosures, account deletion/support processes, testing and Play Console requirements are satisfied.

## Data protection and operations

- Use PostgreSQL, encrypted transport, managed secrets and automated backups in production.
- Apply retention, export, correction and deletion workflows consistent with applicable Kenyan data-protection requirements.
- Treat learner records as sensitive personal data; collect only what schools need and restrict access by role.
- Keep audit records for access to sensitive learner data and administrative actions.
- Monitor errors, payment callbacks, failed jobs and backup restoration.
- Never use real learner data in development fixtures or screenshots.

## Safe migration strategy from the current single-school prototype

1. Add Workspace, School, Membership, Plan, Subscription and audit models without changing existing academic behavior.
2. Create one initial SCHOOL workspace and link the existing local records to it through a data migration. Preserve the existing administrator as its owner.
3. Add workspace foreign keys to academic models, backfill all existing records, then make the fields non-null.
4. Update every queryset, serializer, create/update path, search, aggregate, export and assessment workflow to enforce workspace scope.
5. Add cross-tenant isolation and role-permission tests before enabling public registration.
6. Introduce registration, invitations, workspace switching and secure authentication.
7. Add plans, billing and verified M-Pesa callbacks.
8. Add the Android Capacitor client and release pipeline.

Do not launch multi-tenant registration until the isolation tests pass. Do not apply schema migrations to a live school database without a tested backup and rollback plan.

## Initial product packaging (working proposal)

- School plans: Starter, Standard and Premium, with configurable learner/staff limits and feature entitlements.
- Teacher plan: an individual workspace with personal classes, teaching resources and assessment tools.
- Pricing and exact feature limits remain business decisions and are intentionally not fixed in code or this document.
