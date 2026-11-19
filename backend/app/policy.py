"""The current version of the terms of use and privacy policy.

The text itself is in the frontend (analysis-app/src/config/strings.ts, strings.policy).
Any change to that text needs a new version here: every user is then asked to accept
again before they can upload documents, save the readiness answers, or start an analysis.

Always read it as policy.CURRENT_POLICY_VERSION (not "from app.policy import ..."), so
the value is looked up when it is used.
"""

CURRENT_POLICY_VERSION = "2026-11-19"
