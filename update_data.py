import json
import os
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import urllib.request
import urllib.error

# 1. Współrzędne i stałe
LOCATIONS = {
    "center": {"lat": 49.7186, "lon": 19.0315, "name": "Centrum (470 m)"},
    "summit": {"lat": 49.6844, "lon": 19.0303, "name": "Skrzyczne (1257 m)"},
}

RESORTS_CONFIG = [
    {
        "name": "Szczyrk Mountain Resort",
        "url": "https://www.szczyrkowski.pl/resort/mapa-trasy-i-koleje",
        "check_url": "https://www.szczyrkowski.pl/resort/mapa-trasy-i-koleje",
    },
    {
        "name": "COS Skrzyczne",
        "url": "https://skrzyczne.cos.pl/warunki-i-mapy/warunki",
        "check_url": "https://skrzyczne.cos.pl/warunki-i-mapy/warunki",
    },
    {
        "name": "Beskid Sport Arena",
        "url": "https://beskidsportarena.pl/szczyrk-trasy-narciarskie",
        "check_url": "https://beskidsportarena.pl/szczyrk-trasy-narciarskie",
    },
]

def fetch_weather(lat, lon):
    url = (
        f"https://api.open-meteo.com/v1/forecast?"
        f"latitude={lat}&longitude={lon}"
        f"&current=temperature_2m,apparent_temperature,wind_speed_10m,wind_gusts_10m,weather_code"
        f"&daily=temperature_2m_min,snowfall_sum"
        f"&forecast_days=1"
        f"&timezone=Europe%2FWarsaw"
    )
    with urllib.request.urlopen(url, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))

def weather_code_to_pl(code):
    mapping = {
        0: "bezchmurnie", 1: "pogodnie", 2: "częściowe zachmurzenie", 3: "pochmurno",
        45: "mgła", 48: "szadź", 51: "mżawka", 61: "lekki deszcz", 63: "deszcz",
        71: "lekki śnieg", 73: "śnieg", 75: "intensywny śnieg", 77: "ziarna śnieżne",
        80: "przelotny deszcz", 85: "przelotny śnieg", 95: "burza"
    }
    return mapping.get(code, "zmiennie")

def check_resort_status(resort):
    """Sprawdza status ośrodka według struktury konkretnych stron."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
        ),
        "Accept-Language": "pl-PL,pl;q=0.9",
    }
    req = urllib.request.Request(resort["check_url"], headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            html = resp.read().decode("utf-8", errors="ignore").lower()
    except Exception as e:
        print(f"[SCRAPE] {resort['name']}: brak dostępu ({e})")
        return {"name": resort["name"], "status": "unknown", "note": "Sprawdź trasy", "url": resort["url"]}

    text = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    text = re.sub(r"<style.*?</style>", " ", text, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)

    name = resort["name"]

    # 1. Beskid Sport Arena: tabela tras ("otwarta" / "zamknięta")
    if "beskid sport arena" in name.lower():
        closed_trails = len(re.findall(r"\bzamknięta\b", text))
        open_trails = len(re.findall(r"\botwarta\b", text))
        # W nagłówku tabeli jest napis "Trasa otwarta/O Trasa zamknięta/Z",
        # więc jeśli wykryje po 1 wystąpieniu nagłówkowym, odejmujemy je
        if "trasa otwarta/o" in text and open_trails > 0:
            open_trails -= 1
        if "trasa zamknięta/z" in text and closed_trails > 0:
            closed_trails -= 1
        print(f"[SCRAPE] BSA: open={open_trails}, closed={closed_trails}")
        total = open_trails + closed_trails
        if total > 0:
            if open_trails == 0:
                return {"name": name, "status": "closed", "note": "Zamknięte", "url": resort["url"]}
            if closed_trails > 0:
                return {"name": name, "status": "partial", "note": f"Czynne {open_trails}/{total}", "url": resort["url"]}
            return {"name": name, "status": "open", "note": f"Otwarte {open_trails}/{total}", "url": resort["url"]}

    # 2. COS Skrzyczne: widget wyciągów ("otwarty do HH:MM" / "zamknięty")
    if "cos skrzyczne" in name.lower():
        open_lifts = len(re.findall(r"otwarty\s+do\s+\d{1,2}:\d{2}", text))
        closed_lifts = len(re.findall(r"\bzamknięty\b", text))
        print(f"[SCRAPE] COS: open={open_lifts}, closed={closed_lifts}")
        total = open_lifts + closed_lifts
        if total > 0:
            if open_lifts == 0:
                return {"name": name, "status": "closed", "note": "Zamknięte", "url": resort["url"]}
            if closed_lifts > 0:
                return {"name": name, "status": "partial", "note": f"Czynne {open_lifts}/{total}", "url": resort["url"]}
            return {"name": name, "status": "open", "note": f"Otwarte {open_lifts}/{total}", "url": resort["url"]}

    # 3. SMR: wykrywanie po klasach/tekstach statusu ikon (otwarty/zamknięty/check/close)
    if "mountain resort" in name.lower():
        open_icons = len(re.findall(r'(?:status-open|icon-open|alt=["\']otwart|title=["\']otwart)', html))
        closed_icons = len(re.findall(r'(?:status-closed|icon-closed|alt=["\']zamknięt|title=["\']zamknięt)', html))
        print(f"[SCRAPE] SMR: open_icons={open_icons}, closed_icons={closed_icons}")
        total = open_icons + closed_icons
        if total > 0:
            if open_icons == 0:
                return {"name": name, "status": "closed", "note": "Zamknięte", "url": resort["url"]}
            if closed_icons > 0:
                return {"name": name, "status": "partial", "note": f"Czynne {open_icons}/{total}", "url": resort["url"]}
            return {"name": name, "status": "open", "note": f"Otwarte {open_icons}/{total}", "url": resort["url"]}

    print(f"[SCRAPE] {name}: brak dopasowania (długość tekstu: {len(text)})")
    return {"name": name, "status": "unknown", "note": "Sprawdź trasy", "url": resort["url"]}


def generate_ai_verdict(center, summit, now_pl):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return "Brak klucza API — sprawdź parametry pogody i komunikaty ośrodków poniżej."

    prompt = f"""
Jesteś lokalnym przewodnikiem i koordynatorem narciarskim w Szczyrku.
Aktualny czas: {now_pl.strftime('%A, %H:%M')}.
Dane pogodowe:
- Centrum (470 m): temp {center['temp']}°C (odczuwalna {center['feels']}°C), {center['desc']}, wiatr {center['wind']} km/h.
- Skrzyczne (1257 m): temp {summit['temp']}°C (odczuwalna {summit['feels']}°C), {summit['desc']}, wiatr {summit['wind']} km/h, porywy do {summit['gusts']} km/h.
- Prognoza 24h na górze: min. temp {summit['temp_min']}°C, opad śniegu ~{summit['snow_24h']} cm.

Napisz MAKSYMALNIE 2 krótkie, konkretne zdania po polsku dla turysty sprawdzającego warunki na telefonie.
Zasady:
- Zero przywitań typu "Cześć" czy "Dzień dobry".
- Najpierw wskaż największe ryzyko (np. silny wiatr powyżej 40 km/h na górze, mgła lub duży mróz).
- Podaj jedną praktyczną radę (np. jak się ubrać albo czego się spodziewać na szczycie).
- Nie wymyślaj statusów wyciągów ani korków, jeśli ich nie dostałeś.
""".strip()

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 120}
    }).encode("utf-8")

    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            res_data = json.loads(response.read().decode("utf-8"))
        return res_data["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print(f"Błąd Gemini API: {e}")
        return f"Na Skrzycznem {summit['temp']}°C (porywy do {summit['gusts']} km/h), w centrum {center['temp']}°C."

def main():
    now_pl = datetime.now(timezone.utc).astimezone(ZoneInfo("Europe/Warsaw"))
    c_data = fetch_weather(LOCATIONS["center"]["lat"], LOCATIONS["center"]["lon"])
    s_data = fetch_weather(LOCATIONS["summit"]["lat"], LOCATIONS["summit"]["lon"])

    c_raw = c_data["current"]
    s_raw = s_data["current"]
    c_daily = c_data.get("daily", {})
    s_daily = s_data.get("daily", {})

    center = {
        "temp": round(c_raw["temperature_2m"]),
        "feels": round(c_raw["apparent_temperature"]),
        "wind": round(c_raw["wind_speed_10m"]),
        "gusts": round(c_raw["wind_gusts_10m"]),
        "desc": weather_code_to_pl(c_raw["weather_code"]),
        "temp_min": round(c_daily["temperature_2m_min"][0]) if c_daily.get("temperature_2m_min") else round(c_raw["temperature_2m"]),
        "snow_24h": round(s_daily["snowfall_sum"][0], 1) if s_daily.get("snowfall_sum") else 0.0,
    }
    summit = {
        "temp": round(s_raw["temperature_2m"]),
        "feels": round(s_raw["apparent_temperature"]),
        "wind": round(s_raw["wind_speed_10m"]),
        "gusts": round(s_raw["wind_gusts_10m"]),
        "desc": weather_code_to_pl(s_raw["weather_code"]),
        "temp_min": round(s_daily["temperature_2m_min"][0]) if s_daily.get("temperature_2m_min") else round(s_raw["temperature_2m"]),
        "snow_24h": round(s_daily["snowfall_sum"][0], 1) if s_daily.get("snowfall_sum") else 0.0,
    }

    wind_alert = None
    if summit["gusts"] >= 45:
        wind_alert = (
            f"Silny wiatr na Skrzycznem (porywy do {summit['gusts']} km/h) — "
            "możliwe wstrzymanie kolei linowych i gondoli. Sprawdź komunikaty ośrodków."
        )

    resorts = [check_resort_status(r) for r in RESORTS_CONFIG]
    ai_verdict = generate_ai_verdict(center, summit, now_pl)

    output = {
        "updated_at": now_pl.strftime("%H:%M"),
        "season": "winter",
        "wind_alert": wind_alert,
        "ai_verdict": ai_verdict,
        "weather_center": center,
        "weather_summit": summit,
        "resorts": resorts,
        "traffic": [
            {
                "route": "Z Bielska-Białej (przez Buczkowice)",
                "time": "Sprawdź korek",
                "url": "https://www.google.com/maps/dir/Bielsko-Bia%C5%82a/Szczyrk/"
            },
            {
                "route": "Z Wisły (przez Salmopol / Biały Krzyż)",
                "time": "Sprawdź drogę",
                "url": "https://www.google.com/maps/dir/Wis%C5%82a/Szczyrk/"
            },
            {
                "route": "Z Żywca (przez Łodygowice)",
                "time": "Sprawdź korek",
                "url": "https://www.google.com/maps/dir/%C5%BBywiec/Szczyrk/"
            }
        ],
        "parkings": [
            {
                "name": "Parking pod Gondolą",
                "url": "https://maps.google.com/?q=Szczyrk+Gondola+Parking",
                "status": "Otwarty"
            },
            {
                "name": "Parking Solisko",
                "url": "https://maps.google.com/?q=Szczyrk+Solisko+Parking",
                "status": "Otwarty"
            },
            {
                "name": "Parking Salmopol / Biały Krzyż",
                "url": "https://maps.google.com/?q=Przelecz+Salmopolska+Bialy+Krzyz+Parking",
                "status": "Otwarty"
            }
        ]
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Zapisano data.json o {output['updated_at']}")

if __name__ == "__main__":
    main()
