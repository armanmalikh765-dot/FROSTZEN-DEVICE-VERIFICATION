# FROSTZEN TBC /start TPY - AUTO DEVICE VERIFICATION
# IMPORTANT: Set API_SECRET to the SAME value as Render API_SHARED_SECRET.
# Set WEBAPP_URL to your deployed Render URL. Never put API_SECRET in the website.

import requests

user_id = int(message.from_user.id)
API_SECRET = "PASTE_YOUR_RENDER_API_SHARED_SECRET_HERE"
WEBAPP_URL = "https://frostzen-device-verification.onrender.com/"

# Keep your existing ban check
if Bot.getData("banned_" + str(user_id)):
    bot.sendMessage("🚫 ACCESS DENIED!\n\nYou are blocked from using this bot.")
else:
    try:
        response = requests.get(
            "https://frostzen-device-verification.onrender.com/api/tbc/status",
            params={"user_id": user_id},
            headers={"Authorization": "Bearer " + API_SECRET},
            timeout=15
        )
        result = response.json()
        if response.status_code != 200 or not result.get("ok"):
            bot.sendMessage("⚠️ Verification server is unavailable. Please try /start again later.")
        elif not result.get("verified"):
            bot.sendMessage(
                "🔐 DEVICE VERIFICATION REQUIRED\n\n"
                "Tap the button below and verify this Telegram account to continue.",
                reply_markup={
                    "inline_keyboard": [[
                        {"text": "🔐 VERIFY DEVICE", "web_app": {"url": WEBAPP_URL}}
                    ]]
                }
            )
        else:
            Bot.saveData("registered_user_" + str(user_id), user_id)
            keyboard = [
                [{"text": "👤 Account"}, {"text": "👥 Referral"}],
                [{"text": "🎁 Gift Code"}, {"text": "📺 Watch Ads & Earn"}],
                [{"text": "📊 Statistics"}, {"text": "💰 My Balance"}],
                [{"text": "💸 Withdraw"}]
            ]
            bot.sendMessage(
                "🎉 WELCOME TO FROSTZEN REWARDS BOT!\n\n"
                "🔐 Telegram ID: " + str(user_id) + "\n"
                "✅ Device verified successfully!\n\n"
                "💰 Complete tasks and earn rewards.\n\n"
                "👇 Select an option below.",
                reply_markup={"keyboard": keyboard, "resize_keyboard": True, "is_persistent": True}
            )
    except Exception as e:
        # Fail closed: never show the rewards menu if verification cannot be checked.
        bot.sendMessage("⚠️ Could not check device verification. Please try /start again.\n" + str(e)[:180])
