# ESP32-S2 Reverse TFT Feather Live Stock Dashboard

![ESP32-S2 Reverse TFT Feather running the live stock dashboard](imagefeather.jpg)

A tiny live stock dashboard for the **Adafruit ESP32-S2 Reverse TFT Feather** built with **CircuitPython**.

It connects to WiFi, calls the **Financial Modeling Prep API**, and displays live market data on the Feather’s built-in TFT screen. It also includes button controls for switching stocks, testing WiFi, and launching a colorful animated cat that orbits around the dashboard.

## Features

- Live stock price display
- Daily, weekly, monthly, and 6-month performance
- Dollar change and percent change shown side by side
- Beautiful dark dashboard UI
- Right-aligned large stock price
- Refresh status in the top bar
- Blinking live status indicator
- Last fetched uptime timestamp
- Button-controlled stock switching
- WiFi reconnect/check button
- Colorful animated cat easter egg
- Helpful API error messages for 403, 429, and 500 responses

## Hardware

This project is designed for:

- Adafruit ESP32-S2 Reverse TFT Feather
- CircuitPython
- Built-in TFT display
- Built-in D0, D1, and D2 buttons

No external screen is required.

## Project Files

Your `CIRCUITPY` drive should contain:

```text
CIRCUITPY/
├── code.py
├── settings.toml
└── lib/
    ├── adafruit_requests.mpy
    └── adafruit_display_text/
```

Your GitHub repository can look like this:

```text
repo/
├── README.md
├── code.py
├── settings.example.toml
└── imagefeather.jpg
```

> Do not commit your real WiFi password or real API key to GitHub.

## WiFi Setup

Create a `settings.toml` file on the root of the `CIRCUITPY` drive:

```toml
CIRCUITPY_WIFI_SSID = "your-wifi-name"
CIRCUITPY_WIFI_PASSWORD = "your-wifi-password"
```

The code also includes fallback WiFi logic. If `CIRCUITPY_WIFI_SSID` is missing, it tries:

```python
WIFI_SSID = os.getenv("WIFI_SSID", "RedRover")
WIFI_PASSWORD = os.getenv("WIFI_PASSWORD")
```

This gives the board a backup path for WiFi credentials.

## Financial Modeling Prep API

This project uses the **Financial Modeling Prep API**, also called **FMP**.

The app calls the stable FMP API base URL:

```text
https://financialmodelingprep.com/stable/
```

The code uses two endpoints.

### Quote Endpoint

Used for the current stock price and today’s dollar/percent movement.

```text
https://financialmodelingprep.com/stable/quote?symbol=SPY&apikey=YOUR_API_KEY
```

Example response fields used by the code:

```text
price
change
changePercentage
changesPercentage
```

### Stock Price Change Endpoint

Used for longer time period performance.

```text
https://financialmodelingprep.com/stable/stock-price-change?symbol=SPY&apikey=YOUR_API_KEY
```

Example response fields used by the code:

```text
1D
5D
1W
1M
6M
```

The dashboard uses these fields to show:

```text
Today:   +$X.XX +Y.YY%
1 Week:  +$X.XX +Y.YY%
1 Month: +$X.XX +Y.YY%
6 Month: +$X.XX +Y.YY%
```

## How to Get an FMP API Key

1. Go to the Financial Modeling Prep website.
2. Create an account.
3. Open your FMP dashboard.
4. Find your API key under the API Keys section.
5. Copy the key into `code.py`.

Inside the code, look for:

```python
API_KEY = "YOUR_API_KEY_HERE"
```

Replace it with your own key:

```python
API_KEY = "abc123yourkey"
```

## Important API Key Note

For a personal hardware project, hardcoding the API key in `code.py` is simple and works well.

For a public GitHub repository, do **not** commit your real API key. Use a placeholder instead:

```python
API_KEY = "PASTE_YOUR_FMP_API_KEY_HERE"
```

Then tell users to add their own key before running the project.

## API Error Handling

The dashboard detects common API errors and shows them directly on the TFT.

### 403 — Bad or Missing API Key

Meaning:

```text
Invalid or missing API key
```

How to fix:

```text
Check that your API key is correct and included in every request.
```

### 429 — Rate Limit

Meaning:

```text
Too many requests
```

How to fix:

```text
Increase REFRESH_SECONDS or reduce how often the board calls the API.
```

For example:

```python
REFRESH_SECONDS = 120
```

### 500 — FMP Server Error

Meaning:

```text
Internal server error from FMP
```

How to fix:

```text
Wait and try again later, or check FMP API status.
```

## Button Controls

The built-in buttons make the dashboard interactive.

| Button | Action |
|---|---|
| D0 | Cycle to the next stock |
| D1 | Show colorful animated cat |
| D2 | Check and refresh WiFi |

## D0: Stock Picker

Pressing **D0** cycles through a list of major stocks.

Default list:

```python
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
```

Each press selects the next symbol, updates the title, fetches fresh data, and redraws the dashboard.

The app starts on:

```python
START_SYMBOL = "SPY"
```

Then D0 cycles through the stock list.

## D1: The Cat Feature

Pressing **D1** launches the cat animation.

This is the fun part.

A tiny vector-drawn cat appears on top of the stock dashboard, orbits around the screen for about 3 seconds, then disappears cleanly. Each time you press D1, the cat changes color.

The cat is drawn directly in CircuitPython using `vectorio` shapes:

- triangle ears
- circular face
- inner ears
- eyes
- nose
- whiskers

The cat colors rotate through:

```python
CAT_COLORS = [
    0xFACC15,  # yellow
    0xFB7185,  # pink
    0x38BDF8,  # blue
    0x34D399,  # green
    0xA78BFA,  # purple
    0xF97316,  # orange
    0xF472B6,  # hot pink
    0x2DD4BF,  # teal
]
```

The animation uses sine and cosine to create a smooth orbit:

```python
x = center_x + math.cos(angle) * radius_x
y = center_y + math.sin(angle) * radius_y
```

A tiny wobble is added so the movement feels more alive:

```python
wobble_x = math.sin(angle * 3) * 2
wobble_y = math.cos(angle * 2) * 2
```

The cat is placed on its own `cat_layer`, which sits above the dashboard. When the animation ends, the code moves the cat offscreen, recreates the layer, and forces a refresh so it disappears completely.

## D2: WiFi Check

Pressing **D2** runs a WiFi check.

It verifies whether the ESP32-S2 is connected. If it is not connected, it tries to reconnect using the WiFi credentials from `settings.toml` or the fallback variables.

If WiFi is working, the screen shows:

```text
WIFI OK
```

and displays the board’s IP address.

If WiFi fails, the screen shows:

```text
WIFI ERR
```

and prompts you to check:

```text
settings.toml
SSID/password
fallback credentials
```

## Button Logic

The ESP32-S2 Reverse TFT Feather buttons do not all behave the same way.

### D0

D0 uses pull-up logic.

Not pressed:

```text
HIGH
```

Pressed:

```text
LOW
```

So the code treats D0 as active-low.

```python
button_d0 = setup_button("D0", digitalio.Pull.UP)
button_pressed(button_d0, "D0", active_high=False)
```

### D1 and D2

D1 and D2 use pull-down logic.

Not pressed:

```text
LOW
```

Pressed:

```text
HIGH
```

So the code treats D1 and D2 as active-high.

```python
button_d1 = setup_button("D1", digitalio.Pull.DOWN)
button_d2 = setup_button("D2", digitalio.Pull.DOWN)

button_pressed(button_d1, "D1", active_high=True)
button_pressed(button_d2, "D2", active_high=True)
```

## How the Dashboard Works

On boot, the board:

1. Loads WiFi credentials.
2. Connects to WiFi.
3. Creates an HTTPS request session.
4. Fetches stock quote data.
5. Fetches stock price change data.
6. Draws the dashboard.
7. Waits for refresh or button input.

The main loop continues forever:

```text
check buttons
check WiFi
fetch API data
update dashboard
wait for next refresh
```

## Display Layout

The screen includes:

```text
Top bar:
- Stock symbol
- Refresh interval
- LIVE / SYNC / ERR status
- Blinking status dot

Main area:
- Large stock price
- Last fetched time
- Market data label

Cards:
- Today
- 1 Week
- 1 Month
- 6 Month
```

Positive moves are shown in green.

Negative moves are shown in red.

Flat or neutral moves are shown in orange.

## Libraries Required

Copy these libraries into the `lib/` folder on the `CIRCUITPY` drive:

```text
adafruit_requests.mpy
adafruit_display_text/
```

These are available from the Adafruit CircuitPython Library Bundle.

## Customizing the Project

### Change the Starting Stock

```python
START_SYMBOL = "SPY"
```

Example:

```python
START_SYMBOL = "AAPL"
```

### Change the Stock Rotation List

```python
TOP_STOCKS = [
    "NVDA",
    "GOOGL",
    "AAPL",
    "MSFT",
    "AMZN",
]
```

### Change Refresh Speed

```python
REFRESH_SECONDS = 60
```

If you hit API rate limits, increase it:

```python
REFRESH_SECONDS = 120
```

### Change Cat Colors

Edit:

```python
CAT_COLORS = [
    0xFACC15,
    0xFB7185,
    0x38BDF8,
]
```

Use standard hex colors.

## Troubleshooting

### The board says `WIFI ERR`

Check:

```text
settings.toml exists
SSID is correct
password is correct
WiFi network is 2.4 GHz
board has been reset after editing settings.toml
```

### The board says `API ERR`

Check:

```text
API key is correct
API key is included in the URL
symbol exists
FMP account is active
you are not over rate limit
```

### D1 does nothing

D1 should use pull-down / active-high logic:

```python
button_d1 = setup_button("D1", digitalio.Pull.DOWN)
```

and:

```python
button_pressed(button_d1, "D1", active_high=True)
```

### The cat gets stuck

The latest code uses a dedicated `cat_layer`, moves the cat offscreen, recreates the layer, and forces a display refresh after the animation.

If it still appears stuck, reset the board once after copying the latest code.

## Project Summary

This project turns the ESP32-S2 Reverse TFT Feather into a small live market dashboard with personality.

It is useful as:

- a tiny desk stock ticker
- a CircuitPython WiFi demo
- an API demo
- a button input demo
- a TFT dashboard project
- a fun interactive hardware toy

And of course, it has a rotating rainbow cat.
