# ShulePulse product and technical architecture

## Confirmed product decisions

- Launch the web platform and Android application as coordinated products.
- Android app audiences: school administrators and teachers.
- Subscription and payment features are deliberately excluded from the first release.
- Do not show subscription prices, payment prompts, checkout or subscription access restrictions in the first-release user experience.
- Keep the codebase modular so subscriptions can be introduced in a later release without disrupting school records.

## Product capabilities

### School administrator workspace
- Register and manage the school workspace and selected education sections.
- Manage staff accounts, roles, classes, streams, learners and subjects.
- Configure academic years, terms, assessments and grading scales.
- Review marks, class/subject summaries, learner progress and performance trends.
- Generate downloadable learner report forms and school-level reports.
- Manage staff accounts, roles and school settings; subscription management is deferred.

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

## Suggested delivery sequence

1. Complete tenant isolation and role-based access in Django.
2. Add secure API authentication for browser and Android clients.
3. Complete the web application: learner records, classes, subjects, marks entry, analytics and downloadable reports.
4. Build the Android app for administrators and teachers against the same secured API.
5. Complete mobile testing, security, privacy, backups and production deployment checks.
6. Revisit subscription and payment features only after the first release is stable.

## Important implementation boundary

This document records the agreed first-release scope. Subscription and payment integration are deferred; no Daraja credentials or live payment flows are part of this release. Android distribution and production hosting are also not yet configured.
