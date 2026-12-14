"""Email summary agent: read new Gmail, pick the important ones, show a popup.

Run once:            py main.py
Check every 15 min:  py main.py --watch 15
"""

import argparse
import json
import os
import time
import tkinter as tk
from tkinter import ttk

import anthropic

from gmail_reader import fetch_new_emails, get_gmail_service
from summarizer import triage_emails

SEEN_FILE = "seen.json"  # remembers which emails we've already looked at


def load_seen():
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE) as f:
            return set(json.load(f))
    return set()


def save_seen(seen):
    with open(SEEN_FILE, "w") as f:
        json.dump(sorted(seen), f)


def show_popup(important, by_id):
    """Step 3: a small always-on-top window listing the important emails."""
    root = tk.Tk()
    root.title(f"{len(important)} important email(s)")
    root.attributes("-topmost", True)
    root.geometry("520x420")

    frame = ttk.Frame(root, padding=12)
    frame.pack(fill="both", expand=True)

    text = tk.Text(frame, wrap="word", font=("Segoe UI", 10), relief="flat")
    text.tag_configure("subject", font=("Segoe UI", 11, "bold"))
    text.tag_configure("from", foreground="#555555")
    for v in important:
        email = by_id.get(v.id, {})
        text.insert("end", email.get("subject", "") + "\n", "subject")
        text.insert("end", email.get("from", "") + "\n", "from")
        text.insert("end", v.summary + "\n\n")
    text.configure(state="disabled")
    text.pack(fill="both", expand=True)

    ttk.Button(frame, text="Got it", command=root.destroy).pack(pady=(8, 0))
    root.mainloop()


def check_once(service):
    seen = load_seen()
    emails = fetch_new_emails(service, seen)
    print(f"Found {len(emails)} new unread email(s).")
    if not emails:
        return

    try:
        verdicts = triage_emails(emails)
    except anthropic.AuthenticationError:
        print("Claude API key is missing or invalid. Set ANTHROPIC_API_KEY (see README).")
        return
    except anthropic.APIConnectionError:
        print("Couldn't reach the Claude API. Check your internet connection.")
        return
    except anthropic.APIStatusError as e:
        print(f"Claude API error ({e.status_code}): {e.message}")
        return

    for v in verdicts:
        mark = "!!" if v.important else "  "
        print(f"{mark} {v.summary}")

    # Only mark emails as seen once Claude has processed them.
    seen.update(e["id"] for e in emails)
    save_seen(seen)

    important = [v for v in verdicts if v.important]
    if important:
        show_popup(important, {e["id"]: e for e in emails})
    else:
        print("Nothing important right now.")


def main():
    parser = argparse.ArgumentParser(description="Gmail summary agent")
    parser.add_argument("--watch", type=int, metavar="MINUTES",
                        help="keep running and check every N minutes")
    args = parser.parse_args()

    service = get_gmail_service()  # signs you in on the first run

    if args.watch:
        print(f"Checking every {args.watch} minute(s). Press Ctrl+C to stop.")
        while True:
            check_once(service)
            time.sleep(args.watch * 60)
    else:
        check_once(service)


if __name__ == "__main__":
    main()
