# Accounts and live model checks

Start the workspace normally, then open http://127.0.0.1:8000. Choose **Create account** for email/password registration. Registration signs you into the shared workspace as a Requester. Accounts can read shared cases. Authenticated actions are restricted by role. For an isolated training demo with selectable roles, explicitly set RELAY_DEMO_MODE=1 and restart. Keep that switch off for account-based access.

Passwords use Argon2id. Browser sessions use revocable opaque cookies with a seven-day expiration. Sign out from the sidebar. Accounts use the same PostgreSQL database as cases. Social identities are tied to the provider's stable subject ID. An email collision requires using the original method. Password recovery, email ownership verification for local passwords, and account linking are outside this change.

## Configure providers

Add settings to the project's ignored .env file and restart FastAPI. RELAY_PUBLIC_URL is the exact origin of the app, for example http://127.0.0.1:8000. Use HTTPS for a hosted app. Register each callback **exactly** as shown, replacing the origin for a hosted installation.

| Provider | Environment variables | Local callback |
| --- | --- | --- |
| Google | GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET | http://127.0.0.1:8000/api/auth/google/callback |
| GitHub | GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET | http://127.0.0.1:8000/api/auth/github/callback |
| LinkedIn | LINKEDIN_CLIENT_ID and LINKEDIN_CLIENT_SECRET | http://127.0.0.1:8000/api/auth/linkedin/callback |

Use a Google Web application OAuth client, a GitHub OAuth App and a LinkedIn app with the Sign In with LinkedIn using OpenID Connect product. Use a registered HTTPS development origin if a provider requires one. Client secrets belong on the server. Unconfigured providers are labeled **Awaiting setup**. For multiple server processes, set RELAY_OAUTH_STATE_SECRET to one shared, random signing secret. On a single process, an automatically generated state secret lasts until restart.

Provider registration guides: [Google](https://developers.google.com/identity/openid-connect/openid-connect), [GitHub](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps), [LinkedIn](https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/sign-in-with-linkedin-v2).

## Check the real AI model

Set GEMINI_API_KEY locally in .env. Optionally set GEMINI_MODEL to a compatible chat model available to that API account. Restart the server to apply changes. From the project root run:

```powershell
.\.venv\Scripts\python.exe backend\check_live_model_behavior.py
```

The probe sends four synthetic messages through the same interpreter used by the web app. It checks the extracted collection date and branch, calling campaign, product route and delivery route. Each case must use an actual model response. Offline fallback fails the check. Exit 2 means no API key was available. Exit 1 means a call or behavior check failed. A sidebar label of “Gemini configured” means a key is present. The case activity records the interpreter actually used.

To run the account checks independently, use `.\.venv\Scripts\python.exe backend\test_account_sign_in.py`. These checks exercise real password hashing and database sessions. Social callback tests simulate authenticated provider identities and do not test real provider consent.

