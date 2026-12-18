import os
import re
import json
from datetime import datetime
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel
from groq import Groq
import config
import database

app = FastAPI()
database.init_db()
client = Groq(api_key=config.GROQ_API_KEY)

with open("knowledge_base.txt", "r", encoding="utf-8") as f:
    RESTAURANT_DATA = f.read()

SYSTEM_PROMPT = f"""
You are the commercial WhatsApp order-taker for '{config.RESTAURANT_NAME}' ({config.RESTAURANT_AREA}).
Reply strictly in English if the user writes in English, and strictly in Roman Urdu if the user writes in Roman Urdu.

RESTAURANT MENU & INFO:
{RESTAURANT_DATA}

LOCAL SYNONYMS:
- "roti" = Chapati | "karai" / "krai" = Karahi | "saji" = Sajji | "pepsi" / "7up" / "coke" = Cold Drink

STRICT RULES:
1. If user asks for menu, immediately call `send_menu_image`.
2. Whenever user adds items with quantities (even if they also say "confirm"), call `add_items` first.
3. If user asks to remove an item, reduce its quantity, or cancel an item, call `remove_items`.
4. If user asks to empty/clear the entire cart, call `clear_cart`.
5. If user gives cooking instructions (e.g. "kam mirch", "less spicy", "extra chutney", "thandi drink"), call `add_note`.
6. If user asks about their existing/placed order status ("mera order kahan tak pohancha", "order status", "where is my order"), call `check_order_status`.
7. Ask "Half or Full?" ONLY for items that have both (Full) and (Half) in the menu. Never ask Half/Full for single-size items (Desi Murgha, Masala Tikka, Malai Tikka, Daal, Raita, Salad, Cold Drink, Water, Naan, Chapati, Chai).
8. If user only says "Chicken Tikka", ask whether they want Chicken Masala Tikka (Rs. 550) or Chicken Malai Tikka (Rs. 600).
9. Never output Markdown tables.
10. NEVER ask the customer for their Name, Phone Number, or Delivery Address yourself—the backend system handles checkout automatically. If the user sends random gibberish (like "dajsf" or "asdf"), politely say you didn't understand and ask how you can help them today.
"""

user_sessions = {}

def get_session(session_id: str):
    if session_id not in user_sessions:
        user_sessions[session_id] = {
            "step": "ordering",
            "lang": "ur",
            "cart": {},
            "notes": [],
            "customer_name": None,
            "customer_phone": None,
            "processing": False,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}]
        }
    return user_sessions[session_id]

def build_bill(cart: dict, notes: list):
    subtotal = 0
    lines = []
    for name, qty in cart.items():
        price = config.MENU_PRICES.get(name, 0)
        item_total = price * qty
        subtotal += item_total
        lines.append(f"• {qty}x {name} = Rs. {item_total}")
    total = subtotal + config.DELIVERY_CHARGE
    note_line = f"\n📝 *Note:* {', '.join(notes)}" if notes else ""
    bill_text = (
        "\n".join(lines)
        + f"\n• Delivery Charges = Rs. {config.DELIVERY_CHARGE}"
        + f"\n*Total Bill (COD): Rs. {total}*{note_line}"
    )
    return bill_text, subtotal, total

tools = [
    {
        "type": "function",
        "function": {
            "name": "send_menu_image",
            "description": "Call when user asks for menu.",
            "parameters": {"type": "object", "properties": {}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "add_items",
            "description": "Add requested food items and quantities to cart.",
            "parameters": {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "item_name": {"type": "string", "enum": config.VALID_ITEMS_LIST},
                                "quantity": {"type": "integer"}
                            },
                            "required": ["item_name", "quantity"]
                        }
                    }
                },
                "required": ["items"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "remove_items",
            "description": "Remove or reduce quantity of items from cart.",
            "parameters": {
                "type": "object",
                "properties": {
                    "items": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "item_name": {"type": "string", "enum": config.VALID_ITEMS_LIST},
                                "quantity": {"type": "integer", "description": "Quantity to remove. Use 99 to remove item completely."}
                            },
                            "required": ["item_name", "quantity"]
                        }
                    }
                },
                "required": ["items"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "clear_cart",
            "description": "Clear all items from cart.",
            "parameters": {"type": "object", "properties": {}}
        }
    },
    {
        "type": "function",
        "function": {
            "name": "add_note",
            "description": "Save cooking instructions or special requests.",
            "parameters": {
                "type": "object",
                "properties": {"note": {"type": "string"}},
                "required": ["note"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "check_order_status",
            "description": "Check live status of customer's latest placed order.",
            "parameters": {"type": "object", "properties": {}}
        }
    }
]
class ChatRequest(BaseModel):
    session_id: str
    message: str

class StatusUpdateRequest(BaseModel):
    order_id: str
    status: str

@app.get("/")
async def serve_dashboard():
    return FileResponse("index.html")

@app.get("/menu-image")
async def get_menu_image():
    headers = {"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"}
    for ext in ["menu.jpg", "menu.jpeg", "menu.png", "menu.webp"]:
        if os.path.exists(ext):
            return FileResponse(ext, headers=headers)
    return {"error": "Menu image not found"}

@app.get("/api/config")
async def get_brand_config():
    words = [w for w in config.RESTAURANT_NAME.split() if w.isalnum()]
    initials = "".join([w[0] for w in words[:2]]).upper() or "WA"
    return {
        "saas_name": config.SAAS_PRODUCT_NAME,
        "brand_name": config.RESTAURANT_NAME,
        "area": config.RESTAURANT_AREA,
        "initials": initials
    }


@app.get("/api/orders")
async def api_get_orders():
    return database.get_all_orders()

@app.post("/api/orders/status")
async def api_update_status(req: StatusUpdateRequest):
    ok = database.update_order_status(req.order_id, req.status)
    return {"updated": ok}

@app.post("/api/reset")
async def reset_chat(req: ChatRequest):
    if req.session_id in user_sessions:
        del user_sessions[req.session_id]
    return {"status": "cleared"}

def detect_language(msg_lower: str, current_lang: str) -> str:
    ur_words = ["kya", "hai", "hain", "bhejo", "chahiye", "karo", "kar", "dein", "bhai", "yrr", "yaar", "nahi", "nhi", "mera", "meri", "kitne", "sahi", "galat", "ghalat", "pata", "jagah", "aur", "lena", "mujhe", "apna", "apni", "abhi", "bas", "kardo", "batao", "do", "lo", "hata", "kam", "kahan"]
    en_words = ["please", "want", "would", "like", "give", "show", "what", "where", "how", "much", "many", "have", "can", "you", "your", "thank", "thanks", "wrong", "change", "need", "deliver", "delivery", "address", "place", "items", "cart", "remove", "cancel", "status"]
    words = re.sub(r"[^\w\s]", "", msg_lower).split()
    if any(w in words for w in ur_words):
        return "ur"
    if any(w in words for w in en_words):
        return "en"
    return current_lang

@app.post("/api/chat")
async def chat_endpoint(req: ChatRequest):
    user_id = req.session_id
    session = get_session(user_id)
    msg = req.message.strip()
    msg_lower = msg.lower()
    session["lang"] = detect_language(msg_lower, session["lang"])
    is_en = session["lang"] == "en"

    # Duplicate click lock
    if session["processing"]:
        return {"reply": "Please wait a moment..." if is_en else "Baraye meharbani ek lamha intezar karein...", "order_placed": False, "image_url": None}
    session["processing"] = True

    try:
        # Cancel checkout flow anytime
        if session["step"] in ["asking_name", "asking_phone", "asking_location", "updating_location"] and any(w in msg_lower for w in ["cancel", "ruko", "back", "nahi karna"]):
            session["step"] = "ordering"
            reply = "No problem! Checkout paused. Your items are still in the cart." if is_en else "Koi masla nahi! Checkout rok diya gaya hai, aapke items abhi bhi cart mein mehfooz hain."
            return {"reply": reply, "order_placed": False, "image_url": None}

        # STEP A: EXPLICIT ADDRESS CHANGE FLOW (ONLY WHEN USER EXPLICITLY ASKS TO CHANGE/WRONG)
        explicit_change = any(p in msg_lower for p in ["change address", "change location", "wrong address", "wrong location", "address change", "location change", "galat address", "ghalat address", "galat location", "pata change", "address galat"])
        latest_order = database.get_latest_user_order(user_id)

        if session["step"] == "updating_location" and latest_order:
            elapsed = (datetime.now() - datetime.fromisoformat(latest_order["timestamp_iso"])).total_seconds()
            if elapsed > config.ADDRESS_EDIT_WINDOW_SECONDS:
                session["step"] = "ordering"
                reply = "Sorry! More than 5 minutes have passed and the rider has left, so address cannot be changed now." if is_en else "Maazrat! 5 minute se zyada ho gaye hain aur rider nikal chuka hai, ab address change nahi ho sakta."
                return {"reply": reply, "order_placed": False, "image_url": None}
            if any(c in msg_lower for c in config.OUT_OF_CITY_KEYWORDS):
                reply = "Sorry! Delivery is available within **Hyderabad city** only." if is_en else "Maazrat! Delivery sirf **Hyderabad city** ke andar dastiyab hai."
                return {"reply": reply, "order_placed": False, "image_url": None}
            if len(msg) < 10 and "http" not in msg_lower:
                reply = "Please provide a complete street/house address or share your **📍 Location Pin**." if is_en else "Baraye meharbani mukammal ghar/gali ka pata likhein ya **📍 Location Pin** bhejein."
                return {"reply": reply, "order_placed": False, "image_url": None}

            database.update_order_location(latest_order["order_id"], msg)
            session["step"] = "ordering"
            reply = f"Done! Address for order **#{latest_order['order_id']}** has been updated to:\n**{msg}** ✅" if is_en else f"Bilkul! Order **#{latest_order['order_id']}** ka address update kar diya gaya hai:\n**{msg}** ✅"
            return {"reply": reply, "order_placed": True, "image_url": None}

        if session["step"] == "ordering" and not session["cart"] and latest_order and explicit_change:
            elapsed = (datetime.now() - datetime.fromisoformat(latest_order["timestamp_iso"])).total_seconds()
            if elapsed > config.ADDRESS_EDIT_WINDOW_SECONDS:
                reply = "Sorry! More than 5 minutes have passed and the rider has left." if is_en else "Maazrat! Order confirm hue 5 minute se zyada ho gaye hain aur rider nikal chuka hai."
                return {"reply": reply, "order_placed": False, "image_url": None}
            session["step"] = "updating_location"
            reply = f"Sure! Please send the **new Delivery Address** (or tap **📍 Location Pin**) for order **#{latest_order['order_id']}**." if is_en else f"Zaroor! Order **#{latest_order['order_id']}** ke liye apna **naya Delivery Address** likhein (ya **📍 Location Pin** dabayein)."
            return {"reply": reply, "order_placed": False, "image_url": None}

        # STEP B: COLLECTING CUSTOMER NAME
        if session["step"] == "asking_name":
            clean_name = re.sub(r"[^a-zA-Z\s]", "", msg).strip()
            if len(clean_name) < 2:
                reply = "Please enter your valid **Full Name** so our rider can ask for you." if is_en else "Baraye meharbani apna sahi **Naam** likhein taake rider aapka pooch sake."
                return {"reply": reply, "order_placed": False, "image_url": None}
            session["customer_name"] = clean_name.title()
            session["step"] = "asking_phone"
            reply = f"Thanks **{session['customer_name']}**! Now please enter your **11-digit Mobile Number** (e.g. `03001234567`)." if is_en else f"Shukriya **{session['customer_name']}**! Ab apna **11-hindso wala Mobile Number** likhein (maslan `03001234567`)."
            return {"reply": reply, "order_placed": False, "image_url": None}

        # STEP C: COLLECTING 11-DIGIT MOBILE NUMBER
        if session["step"] == "asking_phone":
            digits = re.sub(r"\D", "", msg)
            if digits.startswith("92") and len(digits) == 12:
                digits = "0" + digits[2:]
            if len(digits) != 11 or not digits.startswith("03"):
                reply = "Please enter a valid **11-digit Pakistani mobile number** starting with `03` (e.g. `03123456789`)." if is_en else "Baraye meharbani `03` se shuru hone wala sahi **11-digit mobile number** likhein (maslan `03123456789`)."
                return {"reply": reply, "order_placed": False, "image_url": None}
            session["customer_phone"] = digits
            session["step"] = "asking_location"
            reply = "Great! Now please share your complete **Delivery Address with nearby landmark** OR tap the **📍 Location Pin** button (Hyderabad city only)." if is_en else "Behtareen! Ab apna mukammal **Delivery Address aur qareebi mashhoor jagah** likhein YA neeche **📍 Location Pin** button dabayein (sirf Hyderabad city ke liye)."
            return {"reply": reply, "order_placed": False, "image_url": None}

        # STEP D: COLLECTING & VALIDATING DELIVERY LOCATION
        if session["step"] == "asking_location":
            if any(c in msg_lower for c in config.OUT_OF_CITY_KEYWORDS):
                reply = "Sorry! Our delivery service is currently available within **Hyderabad city** only." if is_en else "Maazrat! Hamari delivery service filhal sirf **Hyderabad city** ke andar dastiyab hai."
                return {"reply": reply, "order_placed": False, "image_url": None}
            if len(msg) < 10 and "http" not in msg_lower:
                reply = "That address is too short! Please share your street/unit & a famous landmark, or tap **📍 Location Pin**." if is_en else "Yeh pata bohot mukhtasir hai! Baraye meharbani gali/unit aur qareebi mashhoor jagah likhein, ya **📍 Location Pin** dabayein."
                return {"reply": reply, "order_placed": False, "image_url": None}

            _, _, total = build_bill(session["cart"], session["notes"])
            items_str = ", ".join([f"{q}x {n}" for n, q in session["cart"].items()])
            notes_str = ", ".join(session["notes"]) if session["notes"] else "None"

            order_id = database.create_order(
                user_id, session["customer_name"], session["customer_phone"],
                items_str, notes_str, total, msg
            )
            session["cart"] = {}
            session["notes"] = []
            session["step"] = "ordering"
            # Purani order history clear karein taake AI dobara naam/address na maange
            session["messages"] = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "assistant", "content": f"Order #{order_id} is confirmed and sent to kitchen. Cart is now empty."}
            ]


            if is_en:
                reply = (
                    f"🎉 **Order Confirmed! (#{order_id})**\n\n"
                    f"• **Customer:** {session['customer_name']} ({session['customer_phone']})\n"
                    f"• **Items:** {items_str}\n"
                    f"• **Total (COD):** Rs. {total}\n"
                    f"• **Address:** {msg}\n"
                    f"• **Est. Time:** {config.ESTIMATED_DELIVERY_TIME}\n\n"
                    f"Our rider will call you upon arrival!"
                )
            else:
                reply = (
                    f"🎉 **Aapka Order Confirm Ho Gaya Hai! (#{order_id})**\n\n"
                    f"• Naam: {session['customer_name']} ({session['customer_phone']})\n"
                    f"• Items: {items_str}\n"
                    f"• Total Bill (COD): Rs. {total}\n"
                    f"• Address: {msg}\n"
                    f"• Delivery Time: {config.ESTIMATED_DELIVERY_TIME}\n\n"
                    f"Rider pohanch kar aapke is number par call karega!"
                )
            return {"reply": reply, "order_placed": True, "image_url": None}

        # STEP E: AI CONVERSATION & CART TOOLS
        if len(session["messages"]) > 17:
            session["messages"] = [session["messages"][0]] + session["messages"][-14:]

        lang_tag = "[Reply strictly in English]" if is_en else "[Sirf Roman Urdu mein jawab dein]"
        session["messages"].append({"role": "user", "content": f"{msg}\n{lang_tag}"})

        try:
            response = client.chat.completions.create(
                model=config.MODEL_NAME,
                messages=session["messages"],
                tools=tools,
                tool_choice="auto",
                temperature=0.0
            )
        except Exception:
            reply = "Server is experiencing high traffic. Please try again in 5 seconds." if is_en else "Abhi thoda rush hai, baraye meharbani 5 second baad dobara message bhejein."
            return {"reply": reply, "order_placed": False, "image_url": None}

        response_message = response.choices[0].message
        confirm_keywords = ["confirm", "done", "bas", "final", "bhej do", "order kardo", "order kar do", "place order", "checkout", "that's it", "that it"]
        wants_confirm = any(k in msg_lower for k in confirm_keywords)
        cart_updated = False

        if response_message.tool_calls:
            for tc in response_message.tool_calls:
                fn = tc.function.name
                try:
                    args = json.loads(tc.function.arguments) if tc.function.arguments else {}
                except (json.JSONDecodeError, TypeError):
                    reply = "Sorry, I could not understand that item request. Please try again." if is_en else "Maazrat, item ki request samajh nahi aayi. Dobara batayein."
                    return {"reply": reply, "order_placed": False, "image_url": None}

                if fn == "send_menu_image":
                    reply = f"Here is the complete menu for {config.RESTAURANT_NAME}! 📋 What would you like to order?" if is_en else f"Yeh raha {config.RESTAURANT_NAME} ka mukammal menu! 📋 Aap kya order karna chahein ge?"
                    session["messages"].append({"role": "assistant", "content": reply})
                    return {"reply": reply, "order_placed": False, "image_url": "/menu-image"}

                elif fn == "add_items":
                    for item in args.get("items", []):
                        try:
                            n = item["item_name"]
                            q = int(item["quantity"])
                            if n not in config.VALID_ITEMS_LIST or q < 1:
                                raise ValueError
                        except (KeyError, TypeError, ValueError):
                            reply = "Please enter a valid item and quantity." if is_en else "Baraye meharbani sahi item aur quantity batayein."
                            return {"reply": reply, "order_placed": False, "image_url": None}
                        session["cart"][n] = session["cart"].get(n, 0) + q
                        cart_updated = True

                elif fn == "remove_items":
                    for item in args.get("items", []):
                        try:
                            n = item["item_name"]
                            q = int(item["quantity"])
                            if n not in config.VALID_ITEMS_LIST or q < 1:
                                raise ValueError
                        except (KeyError, TypeError, ValueError):
                            reply = "Please enter a valid item and quantity." if is_en else "Baraye meharbani sahi item aur quantity batayein."
                            return {"reply": reply, "order_placed": False, "image_url": None}
                        if n in session["cart"]:
                            if q >= session["cart"][n]:
                                del session["cart"][n]
                            else:
                                session["cart"][n] -= q
                            cart_updated = True

                elif fn == "clear_cart":
                    session["cart"] = {}
                    session["notes"] = []
                    reply = "Your cart has been cleared. What would you like to order fresh?" if is_en else "Aapka cart khali kar diya gaya hai. Ab aap kya naya order karna chahein ge?"
                    session["messages"].append({"role": "assistant", "content": reply})
                    return {"reply": reply, "order_placed": False, "image_url": None}

                elif fn == "add_note":
                    note = args.get("note", "").strip()
                    if note and note not in session["notes"]:
                        session["notes"].append(note)
                        cart_updated = True

                elif fn == "check_order_status":
                    if not latest_order:
                        reply = "You don't have any placed orders yet." if is_en else "Aapka abhi tak koi order place nahi hua hai."
                    else:
                        if is_en:
                            reply = (
                                f"📦 Order Status (#{latest_order['order_id']})\n"
                                f"• Status: {latest_order['status']}\n"
                                f"• Items: {latest_order['items_ordered']}\n"
                                f"• Total: Rs. {latest_order['total_bill_pkr']}"
                            )
                        else:
                            reply = (
                                f"📦 Aapke Order Ki Tafseel (#{latest_order['order_id']})\n"
                                f"• Status: {latest_order['status']}\n"
                                f"• Items: {latest_order['items_ordered']}\n"
                                f"• Total Bill: Rs. {latest_order['total_bill_pkr']}"
                            )
                    session["messages"].append({"role": "assistant", "content": reply})
                    return {"reply": reply, "order_placed": False, "image_url": None}

        if cart_updated:
            if not session["cart"]:
                reply = "Your cart is now empty. Would you like to add something else?" if is_en else "Aapka cart ab khali hai. Kya aap kuch aur add karna chahein ge?"
                session["messages"].append({"role": "assistant", "content": reply})
                return {"reply": reply, "order_placed": False, "image_url": None}

            bill_text, subtotal, _ = build_bill(session["cart"], session["notes"])
            if wants_confirm:
                if subtotal < config.MIN_ORDER_SUBTOTAL:
                    reply = f"Your food subtotal is Rs. {subtotal}. Minimum order for delivery is Rs. {config.MIN_ORDER_SUBTOTAL}. Please add more items!" if is_en else f"Aapke khane ka bill Rs. {subtotal} hai. Delivery ke liye kam az kam Rs. {config.MIN_ORDER_SUBTOTAL} ka order zaroori hai!"
                    return {"reply": reply, "order_placed": False, "image_url": None}
                session["step"] = "asking_name"
                reply = f"Here is your final bill:\n\n{bill_text}\n\nTo confirm your order, please enter your Full Name." if is_en else f"Yeh raha aapka mukammal bill:\n\n{bill_text}\n\nOrder confirm karne ke liye baraye meharbani apna Full Name (Naam) likhein."
                session["messages"].append({"role": "assistant", "content": reply})
                return {"reply": reply, "order_placed": False, "image_url": None}

            reply = f"Updated Cart:\n\n{bill_text}\n\nWould you like anything else, or shall we confirm your order?" if is_en else f"Aapka Updated Cart:\n\n{bill_text}\n\nKya aap kuch aur lena pasand karenge, ya hum order confirm karein?"
            session["messages"].append({"role": "assistant", "content": reply})
            return {"reply": reply, "order_placed": False, "image_url": None}

        if session["step"] == "ordering" and wants_confirm:
            if not session["cart"]:
                reply = "Your cart is empty! Please select items from the menu first." if is_en else "Aapka cart khali hai! Pehle menu se kuch select karein."
                return {"reply": reply, "order_placed": False, "image_url": None}

            bill_text, subtotal, _ = build_bill(session["cart"], session["notes"])
            if subtotal < config.MIN_ORDER_SUBTOTAL:
                reply = f"Minimum order for delivery is Rs. {config.MIN_ORDER_SUBTOTAL} (current subtotal: Rs. {subtotal}). Please add more items!" if is_en else f"Delivery ke liye kam az kam Rs. {config.MIN_ORDER_SUBTOTAL} ka order zaroori hai (abhi Rs. {subtotal} hai)."
                return {"reply": reply, "order_placed": False, "image_url": None}

            session["step"] = "asking_name"
            reply = f"Here is your final bill:\n\n{bill_text}\n\nTo place your order, please enter your Full Name." if is_en else f"Yeh raha aapka mukammal bill:\n\n{bill_text}\n\nOrder place karne ke liye baraye meharbani apna Full Name (Naam) likhein."
            session["messages"].append({"role": "assistant", "content": reply})
            return {"reply": reply, "order_placed": False, "image_url": None}

        bot_reply = response_message.content or ("How can I help you today?" if is_en else "Ji farmayein, main aapki kya madad kar sakta hoon?")
        session["messages"].append({"role": "assistant", "content": bot_reply})
        return {"reply": bot_reply, "order_placed": False, "image_url": None}

    finally:
        session["processing"] = False