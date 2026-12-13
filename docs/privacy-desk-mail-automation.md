# Privacy Desk: Mail and weekly automation

## Mail account

The first web integration deliberately supports Gmail only. Use a Gmail account whose address is also the sender address in the Privacy Desk profile. This prevents Gmail SMTP from attempting to send a message with an unrelated Tuta From address.

1. Enable Google's two-step verification.
2. Create an app password in the Google Account security settings.
3. In **E-Mail & Automatik**, enter the Gmail address and app password.
4. Save, then run the SMTP and IMAP connection test.

The app password is stored in `$FDB_HOME/mail-config.json`, with mode `0600`; the containing directory is mode `0700`. It is not returned by any API endpoint. This is local at-rest permission protection, not encryption against root or the service account. Backups of `FDB_HOME` therefore contain this credential and must be protected.

Tuta does not offer ordinary IMAP/SMTP access. It remains a manually operated mailbox in this version. Do not enter Tuta credentials in the Gmail integration.

## Weekly automation

The installer enables `privacy-desk-automation.timer`. It checks once an hour whether the configured weekly schedule is due. The schedule itself (weekday, local time, timezone and new-letter limit) is stored in `$FDB_HOME/automation-config.json`.

The worker runs the existing `fdb_routine` function. It refreshes broker data, prepares letters and forms, reads Gmail replies when enabled and configured, creates follow-ups and records a run log. It never sends mail. CAPTCHA and broker forms remain manual.

The last successful run is stored in `automation-state.json`; recent log entries are in `automation.log`. Both files are private to the service account.

Useful commands inside the container:

```sh
systemctl status privacy-desk-automation.timer
systemctl list-timers privacy-desk-automation.timer
journalctl -u privacy-desk-automation.service -n 100 --no-pager
systemctl start privacy-desk-automation.service
```

The manual **Jetzt manuell ausführen** action in the web UI runs the same existing routine and records its result. Automatic mail sending is intentionally not exposed as a schedule option.
