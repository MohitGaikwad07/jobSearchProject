# Google Cloud Console Setup Guide (Gmail OAuth 2.0)

JobPilot AI sends job application emails directly through your own Gmail account using the official **Gmail API** and **OAuth 2.0**. Your Gmail password is never requested or stored.

## Step 1: Create a Google Cloud Project
1. Go to [Google Cloud Console](https://console.cloud.google.com/).
2. Click the project selector dropdown in the top bar → **New Project**.
3. Name it `JobPilot AI` and click **Create**.
4. Select the new project.

## Step 2: Enable the Gmail API
1. Go to **APIs & Services → Library**.
2. Search for **Gmail API**.
3. Click **Gmail API** → **Enable**.

## Step 3: Configure the OAuth Consent Screen
1. Go to **APIs & Services → OAuth consent screen** (or **Google Auth Platform → Branding / Audience**).
2. Choose **External** (unless using a Google Workspace organization) and click **Create**.
3. Fill in:
   - **App name**: `JobPilot AI`
   - **User support email**: your Gmail address
   - **Developer contact email**: your Gmail address
4. Under **Scopes / Data Access**, add the minimum required scopes:
   - `openid`
   - `https://www.googleapis.com/auth/userinfo.email`
   - `https://www.googleapis.com/auth/userinfo.profile`
   - `https://www.googleapis.com/auth/gmail.send` *(send-only — cannot read/delete inbox)*
5. Under **Test users**, add every Gmail address you want to connect while the app is in Testing mode.
6. Save and continue.

## Step 4: Create OAuth 2.0 Client Credentials
1. Go to **APIs & Services → Credentials** → **+ Create Credentials** → **OAuth client ID**.
2. Application type: **Web application**.
3. Name: `JobPilot AI Web Client`.
4. Under **Authorized JavaScript origins**, add:
   - `http://localhost:5173`
   - `http://localhost:8000`
5. Under **Authorized redirect URIs**, add:
   - `http://localhost:8000/api/gmail/oauth/callback`
6. Click **Create** and copy the **Client ID** and **Client Secret**.

## Step 5: Configure `.env`
Open your root `.env` file and add:

```env
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8000/api/gmail/oauth/callback
```

Restart the FastAPI backend (`python run.py`).

## Step 6: Connect Your Gmail Account
1. Open JobPilot AI (`http://localhost:5173`).
2. Go to **Gmail Settings** (or use Step 1 on the Dashboard).
3. Click **Connect Gmail Account**.
4. Choose your Google account and grant the requested send permission.
5. You'll be redirected back to JobPilot AI with your Gmail address displayed as **Connected**.

You can repeat Step 6 to connect multiple Gmail accounts and pick which sender address to use on each application.

## Troubleshooting
- **`redirect_uri_mismatch`**: Confirm the exact URL in Google Cloud Console matches `GOOGLE_REDIRECT_URI` (`http://localhost:8000/api/gmail/oauth/callback`).
- **`Access blocked: app has not completed the Google verification process`**: Add your Gmail address under **OAuth consent screen → Test users**.
- **`No refresh token received`**: Visit `https://myaccount.google.com/permissions`, revoke JobPilot AI, and reconnect so Google issues a fresh offline `refresh_token`.
