FROSTZEN DEVICE VERIFICATION - UPDATED

RENDER ENVIRONMENT VARIABLES (Render > Service > Environment)
1) BOT_TOKEN = apna Telegram bot token (sirf Render mein; kisi ko share mat karein)
2) ADMIN_PASSWORD = strong admin panel password
3) SESSION_SECRET = long random secret
4) API_SHARED_SECRET = ek long random secret; yehi exact value TBC ke private TPY code mein bhi use hogi
5) DB_PATH = /tmp/frostzen.db (Render Free par temporary; restart/redeploy par data mit sakta hai)

START COMMAND
 gunicorn app:app --bind 0.0.0.0:$PORT

DEPLOY
- ZIP ko extract karke project root ke andar ki files GitHub repo mein replace/upload karein.
- Render par Manual Deploy > Deploy latest commit.
- https://YOUR-RENDER-URL/health kholkar status=ok check karein.
- Admin: /admin/login

TBC STATUS CHECK (HTTP library available hona zaroori)
TBC /start TPY mein server-side check ka example:

import requests
uid = message.from_user.id
API_SECRET = "SAME_API_SHARED_SECRET_AS_RENDER"
r = requests.get(
    "https://frostzen-device-verification.onrender.com/api/tbc/status",
    params={"user_id": uid},
    headers={"Authorization": "Bearer " + API_SECRET},
    timeout=12
)
data = r.json()
if not data.get("ok"):
    bot.sendMessage("Verification status check failed. Please try again.")
elif not data.get("verified"):
    # Yahan apna Telegram Web App VERIFY DEVICE inline button dikhayein.
    bot.sendMessage("Device verification required. Tap Verify Device.")
else:
    # Yahan apna existing FrostZen main menu code chalayein.
    bot.sendMessage("Welcome! Device verified.")

IMPORTANT
- Ye ZIP Render par verification ko SQLite mein save karta hai, security events log karta hai, admin dashboard dikhata hai, aur protected TBC status API deta hai.
- TBC status API integration tabhi chalegi jab Telebot Creator TPY mein requests library/HTTP requests allowed hon. Pehle TBC mein HTTP test karein. API secret ko website HTML/JS, URL, ya public repo mein kabhi na daalein.
- Existing /start code ko upar wale status check ke saath merge karna hoga; ZIP akela TBC ke Bot.getData ko update nahi kar sakta.
- Telegram Web App permanent hardware/IMEI ID read nahi kar sakta. Browser localStorage random ID use hota hai; clearing storage/different WebView may appear as a new device.
- Render Free + /tmp database is NOT durable. Production use ke liye persistent disk/managed database configure karein; otherwise deploy/restart se verified list reset ho sakti hai.
- Verification success page Telegram WebApp close() call karta hai. Bot welcome/menu auto-send ke liye TBC ko status check karke /start par menu render karna hoga.


AUTO MAIN MENU (NEW)
-------------------
Verification successful hone par website backend Telegram Bot API se user ke chat mein Main Menu bhejta hai. Iske liye Render Environment mein BOT_TOKEN bilkul sahi hona zaroori hai. User ne bot ko pehle /start kiya hona chahiye, warna Telegram bot user ko pehle message nahi bhej sakta.

Render par ZIP ki updated files deploy karein, BOT_TOKEN set karein, phir website ko bot ke Web App button se open karke Verify Device karein. Successful response mein menu_sent=true aana chahiye. Agar menu_sent=false ho, Render Logs mein Telegram delivery error check karein.


UPDATE: REPEAT /start + SAME DEVICE BLOCK
- Successful first verification sends the bot Main Menu only once. Repeating Verify Device will not send duplicate menus.
- TBC_START_AUTO_VERIFY.py also avoids repeating the Main Menu on /start when API says menu_sent=true.
- If a different Telegram account tries to verify on a browser/device already linked to another account, the attempted account receives a Telegram message: SAME DEVICE DETECTED - YOU ARE BLOCKED.
- If an account tries another browser after already being bound, it also receives a blocked notice.
- Deploy all updated project files to GitHub, then Render Manual Deploy > Deploy latest commit. Replace the TBC /start TPY code with the updated file and paste the same API_SHARED_SECRET privately.
- IMPORTANT: Browser localStorage device ID is not an immutable hardware ID; clearing app/browser data or using another browser profile can bypass this device fingerprint.


UPDATE: Once a Telegram account is verified, every /start command displays the Main Menu directly. The verification page success message is: "You are welcome, your device is verified successfully." A device already linked to another Telegram account is rejected and a blocked notice is attempted.
