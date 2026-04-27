import os
import time
import ssl
import gc
import math
import board
import wifi
import socketpool
import adafruit_requests
import displayio
import terminalio
import vectorio
import digitalio
from adafruit_display_text import label

# =========================================================
# SETTINGS
# =========================================================
API_KEY = "PLACE HERE"

START_SYMBOL = "SPY"

TOP_STOCKS = [
    "NVDA",
    "GOOGL",
    "AAPL",
    "MSFT",
    "AMZN",
    "AVGO",
    "META",
    "TSLA",
    "WMT",
    "BRK-B",
]

REFRESH_SECONDS = 60

# =========================================================
# COLORS
# =========================================================
BG = 0x0B1220
HEADER = 0x1D4ED8
CARD_BG = 0x111827
TEXT = 0xF8FAFC
MUTED = 0x94A3B8
POS = 0x22C55E
NEG = 0xEF4444
NEUTRAL = 0xF59E0B
SOFT = 0x334155
ACCENT = 0x60A5FA

CAT_DARK = 0xA16207
PINK = 0xF9A8D4
BLACK = 0x020617

CAT_COLORS = [
    0xFACC15,
    0xFB7185,
    0x38BDF8,
    0x34D399,
    0xA78BFA,
    0xF97316,
    0xF472B6,
    0x2DD4BF,
]

# =========================================================
# STATE
# =========================================================
current_symbol = START_SYMBOL
stock_index = -1
cat_color_index = -1

requests_session = None
pool = None

indicator_blink = False
indicator_on = True
indicator_color = POS

# =========================================================
# DISPLAY SETUP
# =========================================================
display = board.DISPLAY

try:
    if display.width < display.height and hasattr(display, "rotation"):
        display.rotation = 270
except Exception:
    pass

WIDTH = display.width
HEIGHT = display.height

root = displayio.Group()


def make_palette(color):
    palette = displayio.Palette(1)
    palette[0] = color
    return palette


def add_rect(x, y, w, h, color):
    palette = make_palette(color)
    rect = vectorio.Rectangle(
        pixel_shader=palette,
        x=x,
        y=y,
        width=w,
        height=h
    )
    root.append(rect)
    return rect, palette


# Background
add_rect(0, 0, WIDTH, HEIGHT, BG)

# Header bar
add_rect(0, 0, WIDTH, 20, HEADER)

title_label = label.Label(
    terminalio.FONT,
    text=current_symbol + " LIVE",
    color=TEXT,
    x=8,
    y=13
)
root.append(title_label)

refresh_label = label.Label(
    terminalio.FONT,
    text="R60s",
    color=TEXT,
    x=82,
    y=13
)
root.append(refresh_label)

status_label = label.Label(
    terminalio.FONT,
    text="BOOT",
    color=TEXT,
    x=WIDTH - 40,
    y=13
)
root.append(status_label)

indicator_rect, indicator_palette = add_rect(WIDTH - 56, 8, 6, 6, POS)

caption_label = label.Label(
    terminalio.FONT,
    text="LAST PRICE",
    color=MUTED,
    x=10,
    y=30
)
root.append(caption_label)

price_group = displayio.Group(scale=2, x=10, y=20)
price_label = label.Label(
    terminalio.FONT,
    text="$0.00",
    color=TEXT,
    x=0,
    y=8
)
price_group.append(price_label)
root.append(price_group)

detail_label = label.Label(
    terminalio.FONT,
    text="Starting...",
    color=ACCENT,
    x=10,
    y=56
)
root.append(detail_label)

last_fetch_label = label.Label(
    terminalio.FONT,
    text="Last: --:--:--",
    color=MUTED,
    x=115,
    y=56
)
root.append(last_fetch_label)

CARD_GAP = 6
CARD_W = (WIDTH - 3 * CARD_GAP) // 2
CARD_H = 32

CARD1_X = CARD_GAP
CARD2_X = CARD_GAP * 2 + CARD_W
ROW1_Y = 64
ROW2_Y = 102

cards = {}


def add_card(key, title, x, y):
    add_rect(x, y, CARD_W, CARD_H, CARD_BG)
    _, accent_palette = add_rect(x, y, CARD_W, 4, SOFT)

    title_obj = label.Label(
        terminalio.FONT,
        text=title,
        color=MUTED,
        x=x + 6,
        y=y + 11
    )
    root.append(title_obj)

    value_obj = label.Label(
        terminalio.FONT,
        text="Loading...",
        color=TEXT,
        x=x + 6,
        y=y + 25
    )
    root.append(value_obj)

    cards[key] = {
        "accent_palette": accent_palette,
        "title_obj": title_obj,
        "value_obj": value_obj,
    }


add_card("today", "TODAY", CARD1_X, ROW1_Y)
add_card("week", "1 WEEK", CARD2_X, ROW1_Y)
add_card("month", "1 MONTH", CARD1_X, ROW2_Y)
add_card("sixm", "6 MONTH", CARD2_X, ROW2_Y)

# Cat layer is always on top.
# We recreate this layer after the animation to make sure the cat disappears.
cat_layer = displayio.Group()
root.append(cat_layer)

try:
    display.root_group = root
except AttributeError:
    display.show(root)

# =========================================================
# UI HELPERS
# =========================================================
def force_refresh():
    try:
        display.refresh(minimum_frames_per_second=0)
    except Exception:
        pass


def reset_cat_layer():
    global cat_layer

    try:
        for i in range(len(cat_layer)):
            try:
                cat_layer[i].x = -300
                cat_layer[i].y = -300
            except Exception:
                pass
    except Exception:
        pass

    force_refresh()
    time.sleep(0.05)

    try:
        root.remove(cat_layer)
    except Exception:
        pass

    cat_layer = displayio.Group()
    root.append(cat_layer)

    force_refresh()
    time.sleep(0.05)


def right_align_price():
    price_width = len(price_label.text) * 12
    price_group.x = WIDTH - price_width - 10


def set_price_text(text, color=TEXT):
    price_label.text = text
    right_align_price()
    price_label.color = color


def right_align_header():
    status_label.x = WIDTH - (len(status_label.text) * 6) - 8
    indicator_rect.x = status_label.x - 10


def set_status(text, color=TEXT, blink=False):
    global indicator_blink, indicator_on, indicator_color

    status_label.text = text
    status_label.color = color

    indicator_blink = blink
    indicator_on = True
    indicator_color = color
    indicator_palette[0] = color

    right_align_header()


def blink_status_dot():
    global indicator_on

    if not indicator_blink:
        indicator_palette[0] = indicator_color
        return

    indicator_on = not indicator_on

    if indicator_on:
        indicator_palette[0] = indicator_color
    else:
        indicator_palette[0] = BG


def pause_with_blink(seconds):
    end_time = time.monotonic() + seconds

    while time.monotonic() < end_time:
        blink_status_dot()
        time.sleep(0.5)


def uptime_stamp():
    total = int(time.monotonic())
    hours = total // 3600
    minutes = (total % 3600) // 60
    seconds = total % 60

    return "{:02d}:{:02d}:{:02d}".format(
        hours,
        minutes,
        seconds
    )


def clear_cards():
    for key in cards:
        cards[key]["value_obj"].text = "N/A"
        cards[key]["value_obj"].color = TEXT
        cards[key]["accent_palette"][0] = SOFT


def set_all_cards(text, color=TEXT, accent=SOFT):
    for key in cards:
        cards[key]["value_obj"].text = text
        cards[key]["value_obj"].color = color
        cards[key]["accent_palette"][0] = accent


# =========================================================
# BUTTON SETUP
# =========================================================
# D0 is pull-up / active-low.
# D1 and D2 are pull-down / active-high.
def setup_button(pin_name, pull):
    try:
        pin = getattr(board, pin_name)
        button = digitalio.DigitalInOut(pin)
        button.direction = digitalio.Direction.INPUT
        button.pull = pull
        print("Button ready:", pin_name)
        return button
    except Exception as e:
        print("Button setup failed:", pin_name, e)
        return None


button_d0 = setup_button("D0", digitalio.Pull.UP)
button_d1 = setup_button("D1", digitalio.Pull.DOWN)
button_d2 = setup_button("D2", digitalio.Pull.DOWN)

last_button_values = {
    "D0": True,
    "D1": False,
    "D2": False,
}


def button_pressed(button, name, active_high):
    if button is None:
        return False

    value = button.value
    last_value = last_button_values[name]

    if active_high:
        pressed = (not last_value) and value
    else:
        pressed = last_value and (not value)

    last_button_values[name] = value

    if pressed:
        print("Button pressed:", name)

    return pressed


# =========================================================
# DATA HELPERS
# =========================================================
class ApiError(Exception):
    def __init__(self, status_code, short_msg, long_msg):
        super().__init__(short_msg)
        self.status_code = status_code
        self.short_msg = short_msg
        self.long_msg = long_msg


def quote_url(symbol):
    return (
        "https://financialmodelingprep.com/stable/quote"
        "?symbol=" + symbol +
        "&apikey=" + API_KEY
    )


def change_url(symbol):
    return (
        "https://financialmodelingprep.com/stable/stock-price-change"
        "?symbol=" + symbol +
        "&apikey=" + API_KEY
    )


def explain_http_error(status_code):
    if status_code == 403:
        return (
            "403 BAD KEY",
            "Invalid or missing API key."
        )
    elif status_code == 429:
        return (
            "429 LIMIT",
            "Too many requests. Increase REFRESH_SECONDS."
        )
    elif status_code == 500:
        return (
            "500 SERVER",
            "FinancialModelingPrep server error."
        )
    else:
        return (
            "HTTP {}".format(status_code),
            "Unexpected API error."
        )


def to_float(value):
    if value is None:
        return None

    try:
        if isinstance(value, str):
            value = value.replace("%", "")
            value = value.replace("$", "")
            value = value.replace("(", "")
            value = value.replace(")", "")
            value = value.strip()
        return float(value)
    except Exception:
        return None


def fmt_price(value):
    value = to_float(value)

    if value is None:
        return "N/A"

    return "${:.2f}".format(value)


def fmt_money(value):
    value = to_float(value)

    if value is None:
        return "N/A"

    sign = "+" if value >= 0 else "-"
    return "{}${:.2f}".format(sign, abs(value))


def fmt_pct(value):
    value = to_float(value)

    if value is None:
        return "N/A"

    sign = "+" if value >= 0 else "-"
    return "{}{:.2f}%".format(sign, abs(value))


def color_for_value(value):
    value = to_float(value)

    if value is None:
        return SOFT
    if value > 0:
        return POS
    if value < 0:
        return NEG
    return NEUTRAL


def first_item(data):
    if isinstance(data, list) and len(data) > 0:
        return data[0]

    return data


def get_value(d, keys):
    if not isinstance(d, dict):
        return None

    for key in keys:
        if key in d:
            return d[key]

    return None


def pct_to_dollar_change(current_price, pct_change):
    current_price = to_float(current_price)
    pct_change = to_float(pct_change)

    if current_price is None or pct_change is None:
        return None

    denom = 1.0 + (pct_change / 100.0)

    if denom == 0:
        return None

    previous_price = current_price / denom
    return current_price - previous_price


def set_card_value(card_key, dollar_change, pct_change):
    card = cards[card_key]
    value_obj = card["value_obj"]
    accent_palette = card["accent_palette"]

    if dollar_change is None and pct_change is None:
        value_obj.text = "N/A"
        value_obj.color = TEXT
        accent_palette[0] = SOFT
        return

    line = "{} {}".format(
        fmt_money(dollar_change),
        fmt_pct(pct_change)
    )

    color = color_for_value(pct_change)

    value_obj.text = line
    value_obj.color = color
    accent_palette[0] = color


def get_json_checked(session, url, name):
    response = None

    try:
        response = session.get(url)
        status = response.status_code

        print(name, "status:", status)

        if status != 200:
            short_msg, long_msg = explain_http_error(status)
            raise ApiError(status, short_msg, long_msg)

        data = response.json()

        if isinstance(data, list) and len(data) == 0:
            raise ApiError(
                0,
                "NO DATA",
                "API returned an empty list."
            )

        if isinstance(data, dict):
            if "Error Message" in data:
                raise ApiError(0, "API MSG", str(data["Error Message"]))

            if "error" in data:
                raise ApiError(0, "API ERROR", str(data["error"]))

        return data

    finally:
        if response is not None:
            response.close()

        gc.collect()


def fetch_market_data(session, symbol):
    quote_data = first_item(
        get_json_checked(session, quote_url(symbol), "QUOTE")
    )

    change_data = first_item(
        get_json_checked(session, change_url(symbol), "CHANGE")
    )

    price = get_value(quote_data, ["price"])

    today_dollar = get_value(quote_data, ["change"])

    today_pct = get_value(
        quote_data,
        ["changePercentage", "changesPercentage"]
    )

    if today_pct is None:
        today_pct = get_value(change_data, ["1D"])

    week_pct = get_value(change_data, ["5D", "1W"])
    month_pct = get_value(change_data, ["1M"])
    sixm_pct = get_value(change_data, ["6M"])

    if today_dollar is None:
        today_dollar = pct_to_dollar_change(price, today_pct)

    return {
        "symbol": symbol,
        "price": price,
        "today_dollar": today_dollar,
        "today_pct": today_pct,
        "week_dollar": pct_to_dollar_change(price, week_pct),
        "week_pct": week_pct,
        "month_dollar": pct_to_dollar_change(price, month_pct),
        "month_pct": month_pct,
        "sixm_dollar": pct_to_dollar_change(price, sixm_pct),
        "sixm_pct": sixm_pct,
    }


# =========================================================
# WIFI LOGIC
# =========================================================
def get_wifi_credentials():
    ssid = os.getenv("CIRCUITPY_WIFI_SSID")
    password = os.getenv("CIRCUITPY_WIFI_PASSWORD")

    if not ssid:
        ssid = os.getenv("WIFI_SSID", "RedRover")

    if password is None:
        password = os.getenv("WIFI_PASSWORD")

    return ssid, password


def radio_is_connected():
    try:
        return wifi.radio.connected
    except Exception:
        try:
            return wifi.radio.ipv4_address is not None
        except Exception:
            return False


def connect_wifi():
    ssid, password = get_wifi_credentials()

    if not ssid:
        print("NO SSID")
        return False

    print("WIFI SSID:", ssid)

    if radio_is_connected():
        print("WIFI ALREADY CONNECTED")
        print("IP", wifi.radio.ipv4_address)
        return True

    print("CONNECTING...")

    try:
        if password:
            wifi.radio.connect(ssid, password)
        else:
            wifi.radio.connect(ssid)

        print("IP", wifi.radio.ipv4_address)
        return True

    except Exception as e:
        print("WIFI FAIL", e)
        return False


def setup_requests_session():
    global pool, requests_session

    pool = socketpool.SocketPool(wifi.radio)

    requests_session = adafruit_requests.Session(
        pool,
        ssl.create_default_context()
    )

    gc.collect()


def show_wifi_problem():
    set_status("WIFI", NEG, blink=True)
    set_price_text("WIFI ERR", NEG)

    detail_label.text = "Check WiFi settings"
    detail_label.color = NEG

    clear_cards()

    cards["today"]["value_obj"].text = "Try D2"
    cards["week"]["value_obj"].text = "SSID/password"
    cards["month"]["value_obj"].text = "settings.toml"
    cards["sixm"]["value_obj"].text = "or fallback"

    for key in cards:
        cards[key]["value_obj"].color = TEXT
        cards[key]["accent_palette"][0] = NEG


def do_wifi_check():
    set_status("WIFI", ACCENT, blink=True)
    set_price_text("CHECK", ACCENT)

    detail_label.text = "Checking WiFi..."
    detail_label.color = ACCENT

    last_fetch_label.text = "WiFi check"

    if connect_wifi():
        setup_requests_session()

        set_status("OK", POS, blink=True)
        set_price_text("WIFI OK", POS)

        detail_label.text = "IP " + str(wifi.radio.ipv4_address)
        detail_label.color = POS

        clear_cards()

        cards["today"]["value_obj"].text = "Connected"
        cards["week"]["value_obj"].text = "D0 stock"
        cards["month"]["value_obj"].text = "D1 cat"
        cards["sixm"]["value_obj"].text = "Fetching..."

        for key in cards:
            cards[key]["value_obj"].color = TEXT
            cards[key]["accent_palette"][0] = POS

        pause_with_blink(1.0)
        return True

    show_wifi_problem()
    pause_with_blink(1.0)
    return False


# =========================================================
# DASHBOARD
# =========================================================
def update_dashboard(data):
    price = to_float(data["price"])
    today_pct = to_float(data["today_pct"])

    title_label.text = current_symbol + " LIVE"
    refresh_label.text = "R{}s".format(REFRESH_SECONDS)

    set_price_text(fmt_price(price), TEXT)

    set_status("LIVE", POS, blink=True)

    detail_label.text = "Market data"
    detail_label.color = ACCENT

    last_fetch_label.text = "Last: " + uptime_stamp()

    set_card_value("today", data["today_dollar"], data["today_pct"])
    set_card_value("week", data["week_dollar"], data["week_pct"])
    set_card_value("month", data["month_dollar"], data["month_pct"])
    set_card_value("sixm", data["sixm_dollar"], data["sixm_pct"])

    if today_pct is not None:
        if today_pct > 0:
            price_label.color = POS
        elif today_pct < 0:
            price_label.color = NEG
        else:
            price_label.color = NEUTRAL


def show_api_error(err):
    set_status("ERR", NEG, blink=True)
    set_price_text("API ERR", NEG)

    detail_label.text = err.short_msg
    detail_label.color = NEG

    clear_cards()

    if err.status_code == 403:
        cards["today"]["value_obj"].text = "Bad API key"
        cards["week"]["value_obj"].text = "Check key"
        cards["month"]["value_obj"].text = "Add apikey"
        cards["sixm"]["value_obj"].text = "Try again"

    elif err.status_code == 429:
        cards["today"]["value_obj"].text = "Rate limit"
        cards["week"]["value_obj"].text = "Too fast"
        cards["month"]["value_obj"].text = "Use 120 sec"
        cards["sixm"]["value_obj"].text = "Then retry"

    elif err.status_code == 500:
        cards["today"]["value_obj"].text = "FMP server"
        cards["week"]["value_obj"].text = "API issue"
        cards["month"]["value_obj"].text = "Wait a bit"
        cards["sixm"]["value_obj"].text = "Retry later"

    else:
        cards["today"]["value_obj"].text = err.short_msg
        cards["week"]["value_obj"].text = "Check serial"
        cards["month"]["value_obj"].text = "API/data"
        cards["sixm"]["value_obj"].text = "problem"

    for key in cards:
        cards[key]["value_obj"].color = TEXT
        cards[key]["accent_palette"][0] = NEG


def show_unknown_error(e):
    set_status("ERR", NEG, blink=True)
    set_price_text("UNKNOWN", NEG)

    detail_label.text = "Check serial console"
    detail_label.color = NEG

    clear_cards()

    cards["today"]["value_obj"].text = "Unknown"
    cards["week"]["value_obj"].text = "See serial"
    cards["month"]["value_obj"].text = str(type(e))[:16]
    cards["sixm"]["value_obj"].text = ""

    for key in cards:
        cards[key]["value_obj"].color = TEXT
        cards[key]["accent_palette"][0] = NEG

    print("Unknown error:")
    print(e)


# =========================================================
# D0 STOCK CYCLING
# =========================================================
def cycle_stock():
    global stock_index, current_symbol

    stock_index = (stock_index + 1) % len(TOP_STOCKS)
    current_symbol = TOP_STOCKS[stock_index]

    title_label.text = current_symbol + " LIVE"

    set_status("PICK", ACCENT, blink=True)
    set_price_text(current_symbol, ACCENT)

    detail_label.text = "D0 selected " + current_symbol
    detail_label.color = ACCENT

    clear_cards()
    set_all_cards("Fetching...", TEXT, ACCENT)

    print("D0 selected:", current_symbol)


# =========================================================
# D1 CAT ANIMATION
# =========================================================
def next_cat_color():
    global cat_color_index

    cat_color_index = (cat_color_index + 1) % len(CAT_COLORS)
    return CAT_COLORS[cat_color_index]


def make_cat_group(face_color):
    cat_group = displayio.Group()

    try:
        face_palette = make_palette(face_color)
        dark_palette = make_palette(CAT_DARK)
        pink_palette = make_palette(PINK)
        black_palette = make_palette(BLACK)

        cat_group.append(vectorio.Polygon(
            pixel_shader=face_palette,
            points=[(4, 14), (12, 0), (18, 16)],
            x=0,
            y=0
        ))

        cat_group.append(vectorio.Polygon(
            pixel_shader=face_palette,
            points=[(22, 16), (28, 0), (36, 14)],
            x=0,
            y=0
        ))

        cat_group.append(vectorio.Polygon(
            pixel_shader=pink_palette,
            points=[(9, 12), (12, 5), (15, 13)],
            x=0,
            y=0
        ))

        cat_group.append(vectorio.Polygon(
            pixel_shader=pink_palette,
            points=[(25, 13), (28, 5), (31, 12)],
            x=0,
            y=0
        ))

        cat_group.append(vectorio.Circle(
            pixel_shader=face_palette,
            radius=15,
            x=20,
            y=20
        ))

        cat_group.append(vectorio.Rectangle(
            pixel_shader=black_palette,
            x=12,
            y=16,
            width=4,
            height=5
        ))

        cat_group.append(vectorio.Rectangle(
            pixel_shader=black_palette,
            x=25,
            y=16,
            width=4,
            height=5
        ))

        cat_group.append(vectorio.Rectangle(
            pixel_shader=pink_palette,
            x=19,
            y=23,
            width=4,
            height=3
        ))

        cat_group.append(vectorio.Rectangle(
            pixel_shader=dark_palette,
            x=4,
            y=23,
            width=10,
            height=1
        ))

        cat_group.append(vectorio.Rectangle(
            pixel_shader=dark_palette,
            x=26,
            y=23,
            width=10,
            height=1
        ))

        cat_group.append(vectorio.Rectangle(
            pixel_shader=dark_palette,
            x=5,
            y=27,
            width=9,
            height=1
        ))

        cat_group.append(vectorio.Rectangle(
            pixel_shader=dark_palette,
            x=26,
            y=27,
            width=9,
            height=1
        ))

    except Exception as e:
        print("Cat vector fallback:", e)

        cat_group = displayio.Group(scale=2)

        cat_text = label.Label(
            terminalio.FONT,
            text="=^.^=",
            color=face_color,
            x=0,
            y=8
        )

        cat_group.append(cat_text)

    return cat_group


def cat_animation():
    print("D1 cat animation start")

    face_color = next_cat_color()

    old_status = status_label.text
    old_color = status_label.color
    old_blink = indicator_blink

    set_status("CAT", face_color, blink=True)

    # Start with a totally clean cat layer
    reset_cat_layer()

    cat = make_cat_group(face_color)
    cat_layer.append(cat)

    force_refresh()

    duration = 3.0
    start = time.monotonic()

    center_x = WIDTH // 2
    center_y = HEIGHT // 2

    radius_x = max(20, (WIDTH // 2) - 28)
    radius_y = max(20, (HEIGHT // 2) - 26)

    cat_half_w = 20
    cat_half_h = 20

    frame_delay = 0.016

    while True:
        now = time.monotonic()
        elapsed = now - start

        if elapsed >= duration:
            break

        t = elapsed / duration

        # Exactly 2 smooth full rotations
        angle = t * math.pi * 4

        wobble_x = math.sin(angle * 3) * 2
        wobble_y = math.cos(angle * 2) * 2

        x = center_x + math.cos(angle) * radius_x + wobble_x
        y = center_y + math.sin(angle) * radius_y + wobble_y

        cat.x = int(x - cat_half_w)
        cat.y = int(y - cat_half_h)

        blink_status_dot()
        time.sleep(frame_delay)

    # Move it offscreen first
    cat.x = -300
    cat.y = -300
    force_refresh()
    time.sleep(0.1)

    # Then remove and recreate the whole cat layer
    reset_cat_layer()

    set_status(old_status, old_color, old_blink)

    force_refresh()

    print("D1 cat animation done")


# =========================================================
# BUTTON ACTIONS
# =========================================================
def handle_buttons():
    if button_pressed(button_d0, "D0", active_high=False):
        cycle_stock()
        time.sleep(0.2)
        return "FETCH"

    if button_pressed(button_d1, "D1", active_high=True):
        cat_animation()
        time.sleep(0.2)
        return "NO_FETCH"

    if button_pressed(button_d2, "D2", active_high=True):
        ok = do_wifi_check()
        time.sleep(0.2)

        if ok:
            return "FETCH"

        return "NO_FETCH"

    return None


def wait_for_refresh_or_button(seconds):
    end_time = time.monotonic() + seconds
    last_blink_time = 0

    while time.monotonic() < end_time:
        action = handle_buttons()

        if action == "FETCH":
            return

        now = time.monotonic()

        if now - last_blink_time >= 0.5:
            blink_status_dot()
            last_blink_time = now

        time.sleep(0.05)


# =========================================================
# STARTUP WIFI
# =========================================================
set_status("WIFI", ACCENT, blink=True)
set_price_text("BOOT", ACCENT)

refresh_label.text = "R{}s".format(REFRESH_SECONDS)

detail_label.text = "Connecting WiFi..."
detail_label.color = ACCENT

if connect_wifi():
    print("WIFI CONNECTED")

    setup_requests_session()

    set_status("OK", POS, blink=True)
    set_price_text("WIFI OK", POS)

    detail_label.text = "IP " + str(wifi.radio.ipv4_address)
    detail_label.color = POS

    pause_with_blink(1.0)

else:
    print("WIFI NOT CONNECTED")

    show_wifi_problem()
    pause_with_blink(1.0)


# =========================================================
# MAIN LOOP
# =========================================================
while True:
    try:
        action = handle_buttons()

        if action == "NO_FETCH":
            wait_for_refresh_or_button(0.5)
            continue

        if not radio_is_connected() or requests_session is None:
            set_status("WIFI", ACCENT, blink=True)

            detail_label.text = "Rechecking WiFi..."
            detail_label.color = ACCENT

            if connect_wifi():
                setup_requests_session()
            else:
                show_wifi_problem()
                wait_for_refresh_or_button(5)
                continue

        set_status("SYNC", ACCENT, blink=True)

        detail_label.text = "Fetching " + current_symbol + "..."
        detail_label.color = ACCENT

        data = fetch_market_data(requests_session, current_symbol)

        update_dashboard(data)

        print("Symbol:", current_symbol)
        print("Price:", data["price"])
        print("Today:", data["today_dollar"], data["today_pct"])
        print("Week:", data["week_dollar"], data["week_pct"])
        print("Month:", data["month_dollar"], data["month_pct"])
        print("6M:", data["sixm_dollar"], data["sixm_pct"])

    except ApiError as e:
        show_api_error(e)

    except Exception as e:
        show_unknown_error(e)

    wait_for_refresh_or_button(REFRESH_SECONDS)
