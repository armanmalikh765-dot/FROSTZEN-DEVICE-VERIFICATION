FROSTZEN DEVICE VERIFICATION (Railway)

LIMITATION: This is browser-installation binding, NOT guaranteed physical-phone identity. Browsers cannot expose IMEI/MAC or a permanent hardware ID. It stores a random ID in localStorage and verifies Telegram WebApp initData cryptographically. It detects a second Telegram account only when the same browser/WebView storage is shared. Clearing storage, using another browser/profile/device, or Telegram WebView isolation can bypass this signal.

DEPLOY:
1. Deploy ZIP contents as a Railway web service.
2. Attach persistent volume mounted at /data.
3. Set variables: BOT_TOKEN (private bot token), ADMIN_PASSWORD (long password), SESSION_SECRET (long random value), DB_PATH=/data/frostzen.db.
4. Deploy; open /health and expect status=ok. Admin at /admin.

TELEBOT CREATOR WEB APP BUTTON (replace URL with Railway HTTPS domain):
reply_markup={"inline_keyboard":[[{"text":"📱 Device Verification","web_app":{"url":"https://YOUR-RAILWAY-DOMAIN/"}}]]}
If TBC cannot combine inline and reply keyboards, send this as a separate message. Open from Telegram, not ordinary browser.

TEST: first account on a browser profile should register; second Telegram account in same shared WebView storage should be blocked. Test actual Telegram Android behavior before relying on it.

IMPORTANT: This ZIP is the web service and admin dashboard only. It does not automatically protect every TBC command. Each command that awards points, handles referrals, gift codes, ads or withdrawals must also query a secure verification status endpoint before proceeding. That TBC integration remains a separate step. Admin reset clears the saved binding.
Keep BOT_TOKEN secret. Use HTTPS and persistent /data volume.
