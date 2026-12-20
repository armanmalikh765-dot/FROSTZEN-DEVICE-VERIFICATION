# FROSTZEN TBC /start TPY - VERIFY ONCE + NO REPEATED MENU
# API_SECRET must exactly match Render API_SHARED_SECRET. Keep it private.
import requests

user_id = int(message.from_user.id)
API_SECRET = "PASTE_THE_SAME_RENDER_API_SHARED_SECRET_HERE"
WEBAPP_URL = "https://frostzen-device-verification.onrender.com/"

if Bot.getData("banned_" + str(user_id)):
    bot.sendMessage("🚫 ACCESS DENIED!\n\nYou are blocked from using this bot.")
else:
    try:
        response = requests.get(
            "https://frostzen-device-verification.onrender.com/api/tbc/status",
            params={"user_id": user_id},
            headers={"Authorization": "Bearer " + API_SECRET}, timeout=15
        )
        result = response.json()
        if response.status_code != 200 or not result.get("ok"):
            bot.sendMessage("⚠️ Verification server unavailable. Please try again later.")
        elif not result.get("verified"):
            bot.sendMessage(
                "🔐 DEVICE VERIFICATION REQUIRED\n\nTap below to verify your device.",
                reply_markup={"inline_keyboard": [[{"text": "🔐 VERIFY DEVICE", "web_app": {"url": WEBAPP_URL}}]]}
            )
        elif result.get("menu_sent") or Bot.getData("fz_menu_sent_" + str(user_id)):
            # Do not send the rewards menu again on repeated /start.
            bot.sendMessage("✅ Your device is already verified. Your Main Menu was already sent.")
        else:
            keyboard = [
                [{"text": "👤 Account"}, {"text": "👥 Referral"}],
                [{"text": "🎁 Gift Code"}, {"text": "📺 Watch Ads & Earn"}],
                [{"text": "📊 Statistics"}, {"text": "💰 My Balance"}],
                [{"text": "💸 Withdraw"}]
            ]
            bot.sendMessage(
                "🎉 WELCOME TO FROSTZEN REWARDS BOT!\n\n🔐 Device verified successfully!\n\n👇 Select an option below.",
                reply_markup={"keyboard": keyboard, "resize_keyboard": True, "is_persistent": True}
            )
            Bot.saveData("fz_menu_sent_" + str(user_id), True)
    except Exception as e:
        bot.sendMessage("⚠️ Could not check device verification. Please try again later.\n" + str(e)[:160])
