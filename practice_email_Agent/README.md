# Email Summary Agent

Reads your new Gmail, asks Claude which emails are important, and shows a popup with short summaries.

```
gmail_reader.py  -> signs in to Google, fetches unread emails (Gmail API)
summarizer.py    -> sends them to Claude, gets back important yes/no + summary
main.py          -> ties it together and shows the popup (tkinter)
```

## What you need

1. **Python** (you have 3.14, use the `py` command)
2. **A Google Cloud project with the Gmail API on**, plus a `credentials.json` file (steps below)
3. **A Claude API key** from https://console.anthropic.com (API usage is paid per use; a day of emails costs cents)

## 1. Set up Google sign-in (one time, ~10 minutes)

1. Go to https://console.cloud.google.com and create a new project (e.g. "email-agent").
2. **APIs & Services → Library**, search **Gmail API**, click **Enable**.
3. **APIs & Services → OAuth consent screen** (may be called "Google Auth Platform"):
   - User type: **External**. Fill in the app name and your email.
   - Under **Audience / Test users**, add your own Gmail address.
     (While the app is in "Testing" mode only test users can sign in. That's fine for you.)
4. **APIs & Services → Credentials → Create credentials → OAuth client ID**
   - Application type: **Desktop app**
   - Click **Download JSON**, rename the file to `credentials.json`, and put it in this folder.

## 2. Set your Claude API key

Create a key at https://console.anthropic.com → API Keys, then in PowerShell:

```powershell
setx ANTHROPIC_API_KEY "paste-your-key-here"
```

Close and reopen your terminal so it picks up the new variable.

## 3. Install and run

```powershell
py -m pip install -r requirements.txt
```

```powershell
py main.py
```

The first run opens your browser. Sign in, and you'll see "Google hasn't verified this app". That's expected for your own test app: click **Continue**, then **Allow**. A `token.json` is saved so you won't need to sign in again.

To keep it running and check every 15 minutes:

```powershell
py main.py --watch 15
```

## Files you must keep private

`credentials.json`, `token.json` and your API key give access to your email/account. They're listed in `.gitignore`; never upload or share them. To revoke access, delete `token.json` and remove the app at https://myaccount.google.com/permissions.

## Ideas for next steps

- Run it automatically with Windows Task Scheduler instead of `--watch`
- Add a "Open in Gmail" button (link: `https://mail.google.com/mail/u/0/#inbox/<id>`)
- Let it mark emails as read (needs the `gmail.modify` scope; delete `token.json` after changing scopes)
