import os

# --- API & SECURITY ---
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "gsk_xyz")
MODEL_NAME = "openai/gpt-oss-120b"

# --- WHITE-LABEL SAAS & RESTAURANT BRANDING ---
SAAS_PRODUCT_NAME = "WhatsApp Auto Ordering System"
RESTAURANT_NAME = "WhatsApp Auto Ordering System"  # Client restaurant ka naam yahan likhein
RESTAURANT_AREA = "Hyderabad, Pakistan"
ALLOWED_CITY = "hyderabad"
OUT_OF_CITY_KEYWORDS = ["karachi", "lahore", "islamabad", "jamshoro", "kotri", "tandojam", "mirpurkhas", "sukkur", "multan"]


# --- BUSINESS RULES ---
DELIVERY_CHARGE = 150
MIN_ORDER_SUBTOTAL = 500
ESTIMATED_DELIVERY_TIME = "40 - 45 mins"
OPEN_HOUR = 12   # 12:00 PM
CLOSE_HOUR = 2   # 2:00 AM (Next Day)
ADDRESS_EDIT_WINDOW_SECONDS = 300  # 5 Minutes

# --- COMPLETE MENU & PRICING ---
MENU_PRICES = {
    "Special Desi Murgha (Zinda)": 2400,
    "Desi Murgha White": 2900,
    "Desi Murgha Green": 2900,
    "Desi Murgha Brown": 2400,
    "Desi Murgha Angara with Rice": 2900,
    "Chicken Karahi (Full)": 2200,
    "Chicken Karahi (Half)": 1100,
    "Chicken Karahi White (Full)": 2700,
    "Chicken Karahi White (Half)": 1350,
    "Chicken Karahi Brown (Full)": 2200,
    "Chicken Karahi Brown (Half)": 1100,
    "Chicken Karahi Green (Full)": 2700,
    "Chicken Karahi Green (Half)": 1350,
    "Chicken Karahi Makhni (Full)": 2500,
    "Chicken Karahi Makhni (Half)": 1250,
    "Chicken Pakora (Full)": 2500,
    "Chicken Pakora (Half)": 1250,
    "Ch. Angara with Rice (Full)": 2800,
    "Ch. Angara with Rice (Half)": 1400,
    "Mutton Karahi (Full)": 4200,
    "Mutton Karahi (Half)": 2100,
    "Mutton Pakora (Full)": 4600,
    "Mutton Pakora (Half)": 2300,
    "Mutton White (Full)": 4800,
    "Mutton White (Half)": 2400,
    "Mutton Brown (Full)": 4200,
    "Mutton Brown (Half)": 2100,
    "Mutton Green (Full)": 4800,
    "Mutton Green (Half)": 2400,
    "Mutton Karahi Makhni (Full)": 4500,
    "Mutton Karahi Makhni (Half)": 2250,
    "Mutton Namkeen (Full)": 4200,
    "Mutton Namkeen (Half)": 2100,
    "Mutton Dumpukht with Rice (Full)": 4800,
    "Mutton Dumpukht with Rice (Half)": 2400,
    "Mutton Qeema (Full)": 4700,
    "Mutton Qeema (Half)": 2400,
    "Mutton Sajji (Full)": 4200,
    "Mutton Sajji (Half)": 2100,
    "Chicken Masala Tikka": 550,
    "Chicken Malai Tikka": 600,
    "Chicken Drum Stick Plate (Full)": 900,
    "Chicken Drum Stick Plate (Half)": 450,
    "Chicken Malai Boti Plate (Full)": 1200,
    "Chicken Malai Boti Plate (Half)": 600,
    "Ch. Reshmi Kabab Plate (Full)": 900,
    "Ch. Reshmi Kabab Plate (Half)": 450,
    "Chicken Gola Kabab Plate (Full)": 900,
    "Chicken Gola Kabab Plate (Half)": 450,
    "Chicken Green Boti Plate (Full)": 900,
    "Chicken Green Boti Plate (Half)": 450,
    "Chicken Spicy Boti Plate (Full)": 900,
    "Chicken Spicy Boti Plate (Half)": 450,
    "Brohi Sp. Ch. Gola Kabab (Full)": 1200,
    "Brohi Sp. Ch. Gola Kabab (Half)": 600,
    "Bar BQ Platter (Full)": 7150,
    "Bar BQ Platter (Half)": 4150,
    "Fish Raho (Full)": 2400,
    "Fish Raho (Half)": 1200,
    "Daal Makhni": 300,
    "Daal Fry": 200,
    "Raita": 120,
    "Special Raita": 150,
    "Salad": 100,
    "Special Salad": 150,
    "Cold Drink": 80,
    "Disposable": 150,
    "Water (Large)": 150,
    "Naan": 40,
    "Chapati": 30,
    "Chai": 100
}

VALID_ITEMS_LIST = list(MENU_PRICES.keys())
