"""The current version of the terms of use and privacy policy.

The text itself is in the frontend, in two languages: Arabic in analysis-app/src/config/strings.ts and
English in analysis-app/src/config/strings.en.ts (strings.policy in both). Both languages must always
say the same thing: one version number covers both. Any change to the policy text in EITHER language
needs a new version here: every user is then asked to accept again before they can upload documents,
save the readiness answers, or start an analysis. Each acceptance records the language it was shown in
(policy_acceptances.language: "ar" or "en", validated in auth_schemas.AcceptPolicyIn).

Always read it as policy.CURRENT_POLICY_VERSION (not "from app.policy import ..."), so
the value is looked up when it is used.
"""

CURRENT_POLICY_VERSION = "2026-11-28"
