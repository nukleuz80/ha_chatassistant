🏠 [Home](Home) · 🇩🇪 [Deutsche Version](Fehler-melden)

# Report a bug

As an administrator, open **Settings → Help & contact → Report a bug** in the card. The same button appears when sending a Messenger text message fails.

1. Review the full report in the preview. At the top, describe your steps, what you expected and what happened. Remove anything you prefer to keep private.
2. **Copy** puts the edited text on your clipboard. You can also close the preview.
3. **Open on GitHub** shares the text with GitHub in the URL. This URL may appear in browser history. If the encoded URL exceeds 2,000 characters, the card copies the report and opens a blank issue. Paste the report there and add a title.
4. The issue becomes public when you submit it on GitHub. **Your edits are not redacted.** Leave out names, messages, phone numbers and credentials.

## Help & contact

In **Settings → Help & contact**, select **Idea / question on GitHub** to open a [new issue in ChatAssistant](https://github.com/nukleuz80/ha_chatassistant/issues/new/choose) in a new window. This does not send a bug report. Select **Matrix group** to join the public room [#chatassistant:matrix.org](https://matrix.to/#/#chatassistant:matrix.org). You can also ask questions on the public [Discord server](https://discord.gg/DEp8PMKRex).

Only administrators see **Report a bug**. The report excludes call history, transcripts and doorbell events.

## What does the preview include?

The card prepares the report locally on request. It includes the card, integration and Home Assistant versions, browser or Companion App, and selected diagnostic values for modules, connections, options and counts.

Up to ten recent ChatAssistant entries come from the HA system log. Each entry shows technical details such as severity, line number, count and recognized error class. Free text is omitted. Recognized chat IDs are hashed so they can be matched only within the same report. The list stays empty if the system log is unavailable.

The last ten recognized card JavaScript errors stay in memory until you reload the page. Only the script, line and error type are kept. Nothing is sent automatically.
