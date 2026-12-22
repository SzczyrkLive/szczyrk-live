import json
import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import urllib.request

# 1. Współrzędne i stałe
LOCATIONS = {
    "center": {"lat": 49.7186, "lon": 19.0315, "name": "Centrum (470 m)"},
    "summit": {"lat": 49.6844, "lon": 19.0303, "name": "Skrzyczne (1257 m)"},
}

def fetch_weather(lat, lon):
    url = (
        f"https://api.open-meteo.com/v1/forecast?"
        f"latitude={lat}&longitude={lon}"
        f"&current=temperature_2m,apparent_temperature,wind_speed_10m,wind_gusts_10m,weather_code"
        f"&timezone=Europe%2FWarsaw"
    )
    with urllib.request.urlopen(url, timeout=15) as response:
        data = json.loads(response.read().decode("utf-8"))
    return data["current"]

def weather_code_to_pl(code):
    mapping = {
        0: "bezchmurnie", 1: "pogodnie", 2: "częściowe zachmurzenie", 3: "pochmurno",
        45: "mgła", 48: "szadź", 51: "mżawka", 61: "lekki deszcz", 63: "deszcz",
        71: "lekki śnieg", 73: "śnieg", 75: "intensywny śnieg", 77: "ziarna śnieżne",
        80: "przelotny deszcz", 85: "przelotny śnieg", 95: "burza"
    }
    return mapping.get(code, "zmiennie")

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
    c_raw = fetch_weather(LOCATIONS["center"]["lat"], LOCATIONS["center"]["lon"])
    s_raw = fetch_weather(LOCATIONS["summit"]["lat"], LOCATIONS["summit"]["lon"])

    center = {
        "temp": round(c_raw["temperature_2m"]),
        "feels": round(c_raw["apparent_temperature"]),
        "wind": round(c_raw["wind_speed_10m"]),
        "gusts": round(c_raw["wind_gusts_10m"]),
        "desc": weather_code_to_pl(c_raw["weather_code"]),
    }
    summit = {
        "temp": round(s_raw["temperature_2m"]),
        "feels": round(s_raw["apparent_temperature"]),
        "wind": round(s_raw["wind_speed_10m"]),
        "gusts": round(s_raw["wind_gusts_10m"]),
        "desc": weather_code_to_pl(s_raw["weather_code"]),
    }

    ai_verdict = generate_ai_verdict(center, summit, now_pl)

    output = {
        "updated_at": now_pl.strftime("%H:%M"),
        "season": "winter",
        "ai_verdict": ai_verdict,
        "weather_center": center,
        "weather_summit": summit,
        "resorts": [
            {
                "name": "Szczyrk Mountain Resort",
                "note": "Sprawdź trasy",
                "status": "open",
                "url": "https://www.szczyrkowski.pl/osrodek/warunki-narciarskie"
            },
            {
                "name": "COS Skrzyczne",
                "note": "Sprawdź wyciągi",
                "status": "open",
                "url": "https://skrzyczne.cos.pl/warunki-narciarskie"
            },
            {
                "name": "Beskid Sport Arena",
                "note": "Sprawdź stok",
                "status": "open",
                "url": "https://beskidsportarena.pl/warunki-narciarskie/"
            }
        ],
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
