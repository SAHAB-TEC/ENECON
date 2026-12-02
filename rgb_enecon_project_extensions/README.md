# ENECON Construction Project Extensions

This module ports only additional construction-project features from the
Arabian-Nile source into ENECON, without editing the SDLC base addon.

- Draft state and draft stage for newly created projects.
- Role-controlled start and close buttons, with server-side state guards.
- Analytic account field on construction projects.
- Draft badge, company field and search filters.
- Existing projects are not automatically changed to draft.
- The original company and project-stage record rules are not replaced.

Install only after reviewing the ENECON staging database and confirming the
base construction module is installed. Validate manager/user permissions,
draft-to-ongoing, ongoing-to-closed, the analytic-account company consistency,
and list/kanban/form rendering. No production migration is included.
