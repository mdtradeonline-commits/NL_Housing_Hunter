# Housing Hunter: operator pilot and release
     
Use the existing Railway service. Configure these values using the Railway dashboard, not Git or chats:
- `TELEGRAM_TOKEN`: token for the existing bot, only on the server.
- `TELEGRAM_ADMIN_IDS`: comma-separated Telegram **user IDs** explicitly verified by the owner.
- `BOT_USERNAME`: existing bot username, without @.
- `HOUSING_MODE=pilot` (default): only allowed operators can use the bot in private chats. Non-operators are never notified in the pilot.
- `MOLLIE_API_KEY`: optional for early Telegram checks; in pilot only a test key is allowed. Set the Railway HTTPS domain or `BASE_URL` before testing checkout.
- Mount persistent storage at `/data` before testing or accepting a subscription. If previous subscriber data exists, locate and back it up before replacing its storage.

Use one bot instance to avoid conflicting Telegram polling. Start command: `python main.py`. Health check: `/health`. It returns only a generic status. Look for structured `housing_ops` events in Railway logs for startup, search/source totals, counts and timestamps of successful deliveries, and repeated cycle failures. Empty search results do not prove the listing parser still works; verify candidate URLs against an authorized source.

In the existing bot's private Telegram chat:
1. Owner sends `/admin`: aggregate status only, no payment or subscription changes.
2. Owner sends `/admin_test`: synthetic message only to the requesting owner. It does not count as a subscriber delivery.
3. In a **Mollie test** checkout, check that €9.99 activates a calendar-month subscription once even when the webhook is redelivered. Use verified test data to check actual matching and notification, separately from the synthetic admin message.
4. Confirm restart persistence and that non-operators cannot use the pilot. Verify a permitted live listing source before launch.
5. Switch to live mode and a live Mollie key only after release approval and successful pilot checks. No announcements or ads before that.
     
Run locally: `python -m pip install -r requirements.txt` and `python -m unittest discover -s tests -v`.
