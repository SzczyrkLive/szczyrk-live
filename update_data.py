import json
import os
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import urllib.request

# 1. Współrzędne i endpointy
LOCATIONS = {
    "center": {"lat": 49.7186, "lon": 19.0315, "name": "Centrum (470 m)"},
    "summit": {"lat": 49.6844, "lon": 19.0303, "name": "Skrzyczne (1257 m)"},
}

API_SMR_LIFTS = "https://laravel.szczyrkowski.pl/api/szczyrkowski/lanovky?lang=pl&"
API_COS_BERG = "https://api.skiportal.bergregions.pl/api/external/v1/widgets/698c54452b67471c2b70c9f2"
URL_BSA = "https://beskidsportarena.pl/szczyrk-trasy-narciarskie"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "Accept-Language": "pl-PL,pl;q=0.9",
}


def fetch_url(url, timeout=12):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def fetch_weather(lat, lon):
    url = (
        f"https://api.open-meteo.com/v1/forecast?"
        f"latitude={lat}&longitude={lon}"
        f"&current=temperature_2m,apparent_temperature,wind_speed_10m,wind_gusts_10m,weather_code"
        f"&hourly=temperature_2m,wind_gusts_10m,weather_code"
        f"&daily=temperature_2m_min"
        f"&forecast_days=2"
        f"&timezone=Europe%2FWarsaw"
    )
    with urllib.request.urlopen(url, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_beskidzka_traffic():
    """Pobiera aktualne natężenie ruchu na ul. Beskidzkiej (DW942) z TomTom Traffic Flow API."""
    api_key = os.environ.get("TOMTOM_API_KEY")
    default_res = {
        "status": "unknown",
        "label": "Sprawdź mapę",
        "current_speed": None,
        "free_flow_speed": None,
        "url": "https://www.google.com/maps/dir/Buczkowice/Szczyrk+Gondola/",
    }
    if not api_key:
        print("[TOMTOM] Brak TOMTOM_API_KEY — pomijam.")
        return default_res

    lat, lon = 49.7186, 19.0315  # ul. Beskidzka (DW942), centrum Szczyrku
    url = (
        f"https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json"
        f"?point={lat},{lon}&unit=KMPH&key={api_key}"
    )
    try:
        raw = fetch_url(url, timeout=12)
        data = json.loads(raw)
        flow = data.get("flowSegmentData", {})
        cur = flow.get("currentSpeed")
        free = flow.get("freeFlowSpeed")

        if cur is None or free is None or free <= 0:
            print("[TOMTOM] Brak pełnych danych prędkości w odpowiedzi API.")
            return default_res

        ratio = cur / free
        if ratio >= 0.75:
            status, label = "open", "Płynnie"
        elif ratio >= 0.45:
            status, label = "partial", "Utrudnienia"
        else:
            status, label = "closed", "Korek"

        print(f"[TOMTOM] ul. Beskidzka: {cur}/{free} km/h ({label})")
        return {
            "status": status,
            "label": label,
            "current_speed": round(cur),
            "free_flow_speed": round(free),
            "url": "https://www.google.com/maps/dir/Buczkowice/Szczyrk+Gondola/",
        }
    except Exception as e:
        print(f"[TOMTOM] Błąd pobierania ruchu: {e}")
        return default_res


def weather_code_to_pl(code):
    mapping = {
        0: "bezchmurnie", 1: "pogodnie", 2: "częściowe zachmurzenie", 3: "pochmurno",
        45: "mgła", 48: "szadź", 51: "mżawka", 61: "lekki deszcz", 63: "deszcz",
        71: "lekki śnieg", 73: "śnieg", 75: "intensywny śnieg", 77: "ziarna śnieżne",
        80: "przelotny deszcz", 85: "przelotny śnieg", 95: "burza"
    }
    return mapping.get(code, "zmiennie")


def weather_code_to_icon(code):
    if code in (0, 1):
        return "☀️"
    if code == 2:
        return "⛅"
    if code == 3:
        return "☁️"
    if code in (45, 48):
        return "🌫️"
    if code in (51, 61, 63, 80):
        return "🌧️"
    if code in (71, 73, 75, 77, 85):
        return "❄️"
    if code == 95:
        return "⛈️"
    return "☁️"


def extract_next_hours(weather_data, now_pl, offsets=(1, 3, 5, 7)):
    """Wyciąga prognozę na wybrane najbliższe godziny względem aktualnego czasu."""
    hourly = weather_data.get("hourly", {})
    times = hourly.get("time", [])
    temps = hourly.get("temperature_2m", [])
    gusts = hourly.get("wind_gusts_10m", [])
    codes = hourly.get("weather_code", [])

    if not times:
        return []

    current_key = now_pl.strftime("%Y-%m-%dT%H:00")
    try:
        start_idx = times.index(current_key)
    except ValueError:
        start_idx = 0

    result = []
    for off in offsets:
        idx = start_idx + off
        if idx < len(times):
            result.append({
                "time": times[idx][11:16],
                "temp": round(temps[idx]),
                "gusts": round(gusts[idx]),
                "icon": weather_code_to_icon(codes[idx]),
                "desc": weather_code_to_pl(codes[idx]),
            })
    return result


def status_from_counts(opened, total, label="wyciągów"):
    if total == 0:
        return "unknown", "Sprawdź trasy"
    if opened == 0:
        return "closed", "Zamknięte"
    if opened < total:
        return "partial", f"Czynne {opened}/{total} {label}"
    return "open", f"Otwarte {opened}/{total} {label}"


def parse_smr():
    """Pobiera oficjalną tabelę wyciągów SMR (bez wyciągów COS)."""
    smr_res = {
        "name": "Szczyrk Mountain Resort",
        "status": "unknown",
        "note": "Sprawdź trasy",
        "url": "https://www.szczyrkowski.pl/resort/mapa-trasy-i-koleje",
    }
    try:
        html = fetch_url(API_SMR_LIFTS)
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.S | re.I)

        smr_open = smr_total = 0
        for row in rows:
            row_low = row.lower()
            is_open = bool(re.search(r'alt=["\']czynne["\']', row_low))
            is_closed = bool(re.search(r'alt=["\']nieczynne["\']', row_low))
            if not (is_open or is_closed):
                continue
            if "cos" in row_low:
                continue
            smr_total += 1
            if is_open:
                smr_open += 1

        print(f"[API] SMR koleje: {smr_open}/{smr_total}")
        st, note = status_from_counts(smr_open, smr_total, "kolei")
        smr_res.update({"status": st, "note": note})
    except Exception as e:
        print(f"[API] Błąd pobierania SMR: {e}")

    return smr_res


def parse_cos_berg():
    """Pobiera dokładny status COS Skrzyczne bezpośrednio z API BERG."""
    cos_res = {
        "name": "COS Skrzyczne",
        "status": "unknown",
        "note": "Sprawdź trasy",
        "url": "https://skrzyczne.cos.pl/warunki-i-mapy/warunki",
    }
    try:
        raw = fetch_url(API_COS_BERG)
        data = json.loads(raw)

        # Liczymy trasy COS (numery 21–27) z tablicy "runs"
        runs = data.get("runs") or []
        cos_runs = [
            r for r in runs
            if re.match(r"^\s*(21|22|23|25|26|27)\b", str(r.get("name", "")))
        ]
        if cos_runs:
            opened = sum(1 for r in cos_runs if str(r.get("state", "")).upper() == "OPEN")
            total = len(cos_runs)
            print(f"[BERG API] COS trasy (21-27): {opened}/{total}")
            st, note = status_from_counts(opened, total, "tras")
            cos_res.update({"status": st, "note": note})
            return cos_res

        # Fallback: tablica wyciągów
        lifts = data.get("lifts") or data.get("skiLifts") or []
        if lifts:
            opened = sum(
                1 for l in lifts
                if str(l.get("status", "")).upper() in ("OPEN", "ACTIVE", "WORKING")
            )
            total = len(lifts)
            print(f"[BERG API] COS wyciągi: {opened}/{total}")
            st, note = status_from_counts(opened, total, "wyciągów")
            cos_res.update({"status": st, "note": note})
            return cos_res

        print("[BERG API] Brak dopasowanych tras/wyciągów w JSON.")
    except Exception as e:
        print(f"[BERG API] Błąd pobierania COS: {e}")

    return cos_res


def parse_bsa():
    """Sprawdza tabelę tras na stronie Beskid Sport Arena."""
    bsa_res = {
        "name": "Beskid Sport Arena",
        "status": "unknown",
        "note": "Sprawdź trasy",
        "url": URL_BSA,
    }
    try:
        html = fetch_url(URL_BSA).lower()
        cells = re.findall(r"<td[^>]*>(.*?)</td>", html, flags=re.S)
        open_trails = 0
        closed_trails = 0
        for cell in cells:
            clean = re.sub(r"<[^>]+>", " ", cell).strip()
            if clean == "otwarta":
                open_trails += 1
            elif clean == "zamknięta":
                closed_trails += 1

        if open_trails == 0 and closed_trails == 0:
            text = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
            text = re.sub(r"<style.*?</style>", " ", text, flags=re.S)
            text = re.sub(r"<[^>]+>", " ", text)
            text = re.sub(r"\s+", " ", text)
            closed_trails = len(re.findall(r"\bzamknięta\b", text))
            open_trails = len(re.findall(r"\botwarta\b", text))
            if "trasa otwarta/o" in text and open_trails > 0:
                open_trails -= 1
            if "trasa zamknięta/z" in text and closed_trails > 0:
                closed_trails -= 1

        total = open_trails + closed_trails
        print(f"[SCRAPE] BSA trasy: {open_trails}/{total}")
        st, note = status_from_counts(open_trails, total, "tras")
        bsa_res.update({"status": st, "note": note})
    except Exception as e:
        print(f"[SCRAPE] Błąd pobierania BSA: {e}")

    return bsa_res


def generate_ai_verdict(center, summit, resorts, now_pl):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return "Brak klucza API — sprawdź parametry pogody i komunikaty ośrodków poniżej."

    resorts_summary = "\n".join(
        f"- {r['name']}: {r['note']} (status: {r['status']})"
        for r in resorts
    )

    prompt = f"""
Jesteś lokalnym przewodnikiem i koordynatorem narciarskim w Szczyrku.
Aktualny czas: {now_pl.strftime('%A, %H:%M')}.

Dane pogodowe:
- Centrum (470 m): temp {center['temp']}°C (odczuwalna {center['feels']}°C), {center['desc']}, wiatr {center['wind']} km/h.
- Skrzyczne (1257 m): temp {summit['temp']}°C (odczuwalna {summit['feels']}°C), {summit['desc']}, wiatr {summit['wind']} km/h, porywy do {summit['gusts']} km/h.
- Prognoza 24h na górze: min. temp {summit['temp_min']}°C.

Status ośrodków narciarskich:
{resorts_summary}

Napisz MAKSYMALNIE 2 krótkie, konkretne zdania po polsku dla narciarza sprawdzającego warunki na telefonie.
Zasady:
- Zero przywitań typu "Cześć" czy "Dzień dobry".
- W pierwszym zdaniu wskaż kluczowy warunek pogodowy (np. silny wiatr/porywy powyżej 40 km/h, mróz, mgłę lub opad) oraz realny stan ośrodków (co jest otwarte lub zamknięte).
- W drugim zdaniu daj jedną praktyczną radę (np. czy warto jechać, jak się ubrać albo na który ośrodek zwrócić uwagę).
- Opieraj się wyłącznie na powyższych danych, nic nie zmyślaj.
""".strip()

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 140}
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
    }
    summit = {
        "temp": round(s_raw["temperature_2m"]),
        "feels": round(s_raw["apparent_temperature"]),
        "wind": round(s_raw["wind_speed_10m"]),
        "gusts": round(s_raw["wind_gusts_10m"]),
        "desc": weather_code_to_pl(s_raw["weather_code"]),
        "temp_min": round(s_daily["temperature_2m_min"][0]) if s_daily.get("temperature_2m_min") else round(s_raw["temperature_2m"]),
    }
    summit_forecast = extract_next_hours(s_data, now_pl, offsets=(1, 3, 5, 7))

    wind_alert = None
    if summit["gusts"] >= 45:
        wind_alert = (
            f"Silny wiatr na Skrzycznem (porywy do {summit['gusts']} km/h) — "
            "możliwe wstrzymanie kolei linowych i gondoli. Sprawdź komunikaty ośrodków."
        )

    beskidzka_traffic = fetch_beskidzka_traffic()
    smr_res = parse_smr()
    cos_res = parse_cos_berg()
    bsa_res = parse_bsa()
    resorts = [smr_res, cos_res, bsa_res]
    ai_verdict = generate_ai_verdict(center, summit, resorts, now_pl)

    output = {
        "updated_at": now_pl.strftime("%H:%M"),
        "season": "winter",
        "wind_alert": wind_alert,
        "ai_verdict": ai_verdict,
        "beskidzka_traffic": beskidzka_traffic,
        "weather_center": center,
        "weather_summit": summit,
        "summit_forecast": summit_forecast,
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
