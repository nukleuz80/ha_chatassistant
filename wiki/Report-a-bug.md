🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Fehler-melden)

# Report a bug

As an administrator, open **Settings → Privacy → Report a bug** in the card. The same button appears when sending a Messenger text message fails.

1. Review the full report in the preview. At the top, describe your steps, what you expected and what happened. Remove anything you prefer to keep private.
2. **Copy** puts the edited text on your clipboard. You can also close the preview.
3. **Open on GitHub** shares the text with GitHub in the URL. This URL may appear in browser history. If the encoded URL exceeds 2,000 characters, the card copies the report and opens a blank issue. Paste the report there and add a title.
4. The issue becomes public when you submit it on GitHub. **Your edits are not redacted.** Leave out names, messages, phone numbers and credentials.

## Report a specific entry

In **Calls**, **Recent landline calls**, **Transcripts** and **Recent doorbell events**, select **Report a bug** for the general preview. To include a specific entry, select **Report this error** on its row. Look for the bug icon next to landline calls and doorbell events.

In `context`, the chosen row has `"selected": true`. The report includes up to two visible entries before and after it in display order, respecting your search filter. Reporting the **Latest transcript** on the home screen includes just that entry.

Rows contain technical details such as call status, push notification result or line count. Names, numbers, identifiers, timestamps, conversation content and summaries are omitted.

## What does the preview include?

The card prepares the report locally on request. It includes the card, integration and Home Assistant versions, browser or Companion App, and selected diagnostic values for modules, connections, options and counts.

Up to ten recent ChatAssistant entries come from the HA system log. Each entry shows technical details such as severity, line number, count and recognized error class. Free text is omitted. Recognized chat IDs are hashed so they can be matched only within the same report. The list stays empty if the system log is unavailable.

The last ten recognized card JavaScript errors stay in memory until you reload the page. Only the script, line and error type are kept. Nothing is sent automatically.
