# ESP32-S2 Reverse TFT Feather Live Stock Dashboard

A tiny live stock dashboard for the **Adafruit ESP32-S2 Reverse TFT Feather** built with **CircuitPython**.

It connects to WiFi, calls the **Financial Modeling Prep API**, and displays live market data on the built-in TFT screen. It also includes button controls for switching stocks, testing WiFi, and launching a colorful animated cat that orbits around the dashboard.

## Features

- Live stock price display
- Daily, weekly, monthly, and 6-month performance
- Dollar change and percent change shown together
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

## Files

Your `CIRCUITPY` drive should contain:

```text
CIRCUITPY/
├── code.py
├── settings.toml
└── lib/
    ├── adafruit_requests.mpy
    └── adafruit_display_text/
