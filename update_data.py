import json
import os
import re
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import urllib.error
import urllib.request

# 1. Współrzędne i endpointy
LOCATIONS = {
    "center": {"lat": 49.7186, "lon": 19.0315, "name": "Centrum (470 m)"},
    "summit": {"lat": 49.6844, "lon": 19.0303, "name": "Skrzyczne (1257 m)"},
}

API_SMR_LIFTS = "https://laravel.szczyrkowski.pl/api/szczyrkowski/lanovky?lang=pl&"
API_SMR_SLOPES = "https://laravel.szczyrkowski.pl/api/szczyrkowski/snehove-zjazdovky?lang=pl&"
API_COS_BERG = "https://api.skiportal.bergregions.pl/api/external/v1/widgets/698c54452b67471c2b70c9f2"
URL_BSA = "https://beskidsportarena.pl/szczyrk-trasy-narciarskie"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "Accept-Language": "pl-PL,pl;q=0.9",
}


def fetch_url(url, timeout=14):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def clean_html_text(fragment):
    text = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", text).strip()


def load_previous_data(path="data.json"):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def fetch_weather_both():
    """Pobiera pogodę dla Centrum i Skrzycznego w JEDNYM zapytaniu (z retry przy HTTP 429)."""
    lats = f"{LOCATIONS['center']['lat']},{LOCATIONS['summit']['lat']}"
    lons = f"{LOCATIONS['center']['lon']},{LOCATIONS['summit']['lon']}"
    url = (
        f"https://api.open-meteo.com/v1/forecast?"
        f"latitude={lats}&longitude={lons}"
        f"&current=temperature_2m,apparent_temperature,wind_speed_10m,wind_gusts_10m,weather_code"
        f"&hourly=temperature_2m,wind_gusts_10m,weather_code"
        f"&daily=temperature_2m_min"
        f"&forecast_days=2"
        f"&timezone=Europe%2FWarsaw"
    )
    req = urllib.request.Request(url, headers=HEADERS)

    for attempt, wait_sec in enumerate((3, 8, 15), start=1):
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                data = json.loads(response.read().decode("utf-8"))
            if isinstance(data, list) and len(data) >= 2:
                return data[0], data[1]
            raise ValueError("Nieoczekiwany format odpowiedzi Open-Meteo")
        except urllib.error.HTTPError as e:
            print(f"[WEATHER] HTTP {e.code} (próba {attempt}/3)")
            if e.code == 429 and attempt < 3:
                time.sleep(wait_sec)
                continue
            return None, None
        except Exception as e:
            print(f"[WEATHER] Błąd pobierania pogody (próba {attempt}/3): {e}")
            if attempt < 3:
                time.sleep(wait_sec)
                continue
            return None, None

    return None, None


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


def compute_overall_status(lifts_open, lifts_total, slopes_open, slopes_total):
    total = lifts_total + slopes_total
    opened = lifts_open + slopes_open
    if total == 0:
        return "unknown"
    if opened == 0:
        return "closed"
    if opened == total:
        return "open"
    return "partial"


def build_resort_note(lifts_open, lifts_total, slopes_open, slopes_total):
    parts = []
    if lifts_total > 0:
        parts.append(f"{lifts_open}/{lifts_total} kolei")
    if slopes_total > 0:
        parts.append(f"{slopes_open}/{slopes_total} tras")
    if not parts:
        return "Sprawdź trasy"
    if lifts_open == 0 and slopes_open == 0:
        return "Zamknięte"
    return " • ".join(parts)


def parse_smr_full():
    """
    Pobiera szczegółowe dane SMR (koleje + trasy) z oficjalnych endpointów.
    Zwraca (smr_dict, cos_lifts_fallback) — bo tabela lanovky zawiera też B3/B4/B6 COS.
    """
    smr_lifts = []
    cos_lifts_fallback = []
    smr_slopes = []

    # 1. Koleje linowe (lanovky)
    try:
        html = fetch_url(API_SMR_LIFTS)
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.S | re.I)
        for row in rows:
            row_low = row.lower()
            is_open = bool(re.search(r'alt=["\']czynne["\']', row_low))
            is_closed = bool(re.search(r'alt=["\']nieczynne["\']', row_low))
            if not (is_open or is_closed):
                continue

            lift_type = ""
            for t_name in ("Gondola", "Kanapa", "Orczyk", "Taśma"):
                if re.search(rf'alt=["\']{t_name.lower()}["\']', row_low):
                    lift_type = t_name
                    break

            tds = re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S | re.I)
            texts = [clean_html_text(td) for td in tds]
            name_parts = []
            for txt in texts:
                if not txt:
                    continue
                if re.match(r"^\d+$", txt):
                    break
                name_parts.append(txt)

            lift_name = " ".join(name_parts).strip() or "Wyciąg"
            item = {
                "name": lift_name,
                "open": is_open,
                "type": lift_type,
            }
            if "cos" in row_low:
                cos_lifts_fallback.append(item)
            else:
                smr_lifts.append(item)
    except Exception as e:
        print(f"[SMR API] Błąd pobierania kolei: {e}")

    # 2. Trasy narciarskie (snehove-zjazdovky)
    try:
        html = fetch_url(API_SMR_SLOPES)
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.S | re.I)
        for row in rows:
            row_low = row.lower()
            is_open = bool(re.search(r'alt=["\']czynne["\']', row_low))
            is_closed = bool(re.search(r'alt=["\']nieczynne["\']', row_low))
            if not (is_open or is_closed):
                continue
            if "cos" in row_low:
                continue

            diff = "blue"
            if re.search(r'alt=["\']umiarkowana["\']', row_low):
                diff = "red"
            elif re.search(r'alt=["\']trudna["\']', row_low):
                diff = "black"

            night = "wieczorna" in row_low

            tds = re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S | re.I)
            texts = [clean_html_text(td) for td in tds]

            name_idx = None
            for i, txt in enumerate(texts):
                if len(re.findall(r"[a-zA-ZąćęłńóśźżĄĆĘŁŃÓŚŹŻ]", txt)) >= 3:
                    name_idx = i
                    break

            if name_idx is None:
                continue

            slope_num = ""
            if name_idx > 0 and re.match(r"^\d+[a-z]?$", texts[name_idx - 1], flags=re.I):
                slope_num = texts[name_idx - 1]

            slope_name = f"{slope_num} {texts[name_idx]}".strip()

            snow_cm = None
            for txt in texts[name_idx + 1:]:
                if re.match(r"^\d{1,3}$", txt):
                    snow_cm = int(txt)
                    break

            smr_slopes.append({
                "name": slope_name,
                "open": is_open,
                "difficulty": diff,
                "snow_cm": snow_cm,
                "night": night,
            })
    except Exception as e:
        print(f"[SMR API] Błąd pobierania tras: {e}")

    lifts_open = sum(1 for x in smr_lifts if x["open"])
    lifts_total = len(smr_lifts)
    slopes_open = sum(1 for x in smr_slopes if x["open"])
    slopes_total = len(smr_slopes)
    snow_vals = [s["snow_cm"] for s in smr_slopes if s["snow_cm"] and s["snow_cm"] > 0]
    max_snow = max(snow_vals) if snow_vals else None

    print(f"[SMR API] Koleje: {lifts_open}/{lifts_total}, Trasy: {slopes_open}/{slopes_total}")

    smr_res = {
        "id": "smr",
        "name": "Szczyrk Mountain Resort",
        "status": compute_overall_status(lifts_open, lifts_total, slopes_open, slopes_total),
        "note": build_resort_note(lifts_open, lifts_total, slopes_open, slopes_total),
        "lifts_open": lifts_open,
        "lifts_total": lifts_total,
        "slopes_open": slopes_open,
        "slopes_total": slopes_total,
        "max_snow_cm": max_snow,
        "lifts": smr_lifts,
        "slopes": smr_slopes,
        "url": "https://www.szczyrkowski.pl/resort/mapa-trasy-i-koleje",
    }
    return smr_res, cos_lifts_fallback


def parse_cos_berg_full(cos_lifts_fallback):
    """Pobiera koleje i trasy COS Skrzyczne z API BERG (z fallbackiem kolei z tabeli SMR)."""
    cos_lifts = []
    cos_slopes = []
    max_snow = None

    try:
        raw = fetch_url(API_COS_BERG)
        data = json.loads(raw)

        w_max = (data.get("weather") or {}).get("maxSnowCoverThickness")
        if isinstance(w_max, (int, float)) and w_max > 0:
            max_snow = int(w_max)

        # 1. Trasy COS (numery 21–27)
        diff_map = {"BLUE": "blue", "RED": "red", "BLACK": "black", "GREEN": "green"}
        for r in (data.get("runs") or []):
            name = str(r.get("name", "")).strip()
            if not re.match(r"^\s*(21|22|23|25|26|27)\b", name):
                continue
            is_open = str(r.get("state", "")).upper() == "OPEN"
            snow = r.get("snowCoverThickness")
            snow_cm = int(snow) if isinstance(snow, (int, float)) and snow >= 0 else None
            cos_slopes.append({
                "name": name,
                "open": is_open,
                "difficulty": diff_map.get(str(r.get("category", "")).upper(), "blue"),
                "snow_cm": snow_cm,
                "night": bool(r.get("artificialLight")),
            })

        # 2. Wyciągi COS z BERG API (odfiltrowujemy SMR i zjeżdżalnię grawitacyjną)
        raw_lifts = data.get("lifts") or data.get("skiLifts") or []
        for l in raw_lifts:
            name = str(l.get("name", "")).strip()
            name_low = name.lower()
            if "zjeżdżalnia" in name_low or "gondola" in name_low or "hala skrzyczeńska" in name_low:
                continue
            if not re.search(r"\b(b3|b4|b6|c\s*10|c\s*11|c\s*12|jaworzyna|skrzyczne|doliny)\b", name_low):
                continue

            st = str(l.get("status", "")).upper()
            is_open = st in ("OPEN", "OPENED", "ACTIVE", "WORKING", "CLOSING_SOON") or l.get("open") is True

            ltype = ""
            raw_type = str(l.get("liftType", "")).lower()
            if "chair" in raw_type or "kolej" in name_low:
                ltype = "Kanapa"
            elif "t_bar" in raw_type or "orczyk" in name_low or "talerzyk" in name_low:
                ltype = "Orczyk"
            elif "belt" in raw_type or "taśma" in name_low:
                ltype = "Taśma"

            cos_lifts.append({
                "name": name,
                "open": is_open,
                "type": ltype,
            })
    except Exception as e:
        print(f"[BERG API] Błąd pobierania COS: {e}")

    if not cos_lifts and cos_lifts_fallback:
        cos_lifts = cos_lifts_fallback

    if not max_snow:
        snow_vals = [s["snow_cm"] for s in cos_slopes if s["snow_cm"] and s["snow_cm"] > 0]
        max_snow = max(snow_vals) if snow_vals else None

    lifts_open = sum(1 for x in cos_lifts if x["open"])
    lifts_total = len(cos_lifts)
    slopes_open = sum(1 for x in cos_slopes if x["open"])
    slopes_total = len(cos_slopes)

    print(f"[BERG API] COS Koleje: {lifts_open}/{lifts_total}, Trasy: {slopes_open}/{slopes_total}")

    return {
        "id": "cos",
        "name": "COS Skrzyczne",
        "status": compute_overall_status(lifts_open, lifts_total, slopes_open, slopes_total),
        "note": build_resort_note(lifts_open, lifts_total, slopes_open, slopes_total),
        "lifts_open": lifts_open,
        "lifts_total": lifts_total,
        "slopes_open": slopes_open,
        "slopes_total": slopes_total,
        "max_snow_cm": max_snow,
        "lifts": cos_lifts,
        "slopes": cos_slopes,
        "url": "https://skrzyczne.cos.pl/warunki-i-mapy/warunki",
    }


def parse_bsa_full():
    """Sprawdza tabelę tras na stronie Beskid Sport Arena i wyciąga pojedyncze wiersze."""
    bsa_slopes = []
    open_trails = 0
    closed_trails = 0

    try:
        html = fetch_url(URL_BSA)
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, flags=re.S | re.I)

        for row in rows:
            tds = re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S | re.I)
            if not tds:
                continue
            cells = [clean_html_text(td) for td in tds]
            cells_low = [c.lower() for c in cells]

            is_open = any(c == "otwarta" for c in cells_low)
            is_closed = any(c == "zamknięta" for c in cells_low)
            if not (is_open or is_closed):
                continue

            name_parts = []
            for c in cells:
                cl = c.lower()
                if not c or cl in ("otwarta", "zamknięta", "o", "z"):
                    continue
                if re.match(r"^\d+\s*m$", cl):
                    break
                name_parts.append(c)
                if len(name_parts) >= 2:
                    break

            slope_name = " — ".join(name_parts).strip() or f"Trasa {len(bsa_slopes) + 1}"
            row_low = row.lower()
            diff = "blue"
            if "czerwona" in row_low or "red" in row_low:
                diff = "red"
            elif "czarna" in row_low or "black" in row_low:
                diff = "black"
            elif "zielona" in row_low or "green" in row_low:
                diff = "green"

            bsa_slopes.append({
                "name": slope_name,
                "open": is_open,
                "difficulty": diff,
                "snow_cm": None,
                "night": "oświetlona" in row_low or "wieczorn" in row_low,
            })

        if bsa_slopes:
            open_trails = sum(1 for s in bsa_slopes if s["open"])
            closed_trails = len(bsa_slopes) - open_trails
        else:
            html_low = html.lower()
            cells = re.findall(r"<td[^>]*>(.*?)</td>", html_low, flags=re.S)
            for cell in cells:
                clean = clean_html_text(cell)
                if clean == "otwarta":
                    open_trails += 1
                elif clean == "zamknięta":
                    closed_trails += 1

        total = open_trails + closed_trails
        print(f"[SCRAPE] BSA trasy: {open_trails}/{total}")
    except Exception as e:
        print(f"[SCRAPE] Błąd pobierania BSA: {e}")
        total = 0

    return {
        "id": "bsa",
        "name": "Beskid Sport Arena",
        "status": compute_overall_status(0, 0, open_trails, total),
        "note": build_resort_note(0, 0, open_trails, total),
        "lifts_open": 0,
        "lifts_total": 0,
        "slopes_open": open_trails,
        "slopes_total": total,
        "max_snow_cm": None,
        "lifts": [],
        "slopes": bsa_slopes,
        "url": URL_BSA,
    }


def generate_ai_verdict(center, summit, resorts, beskidzka_traffic, now_pl):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return "Brak klucza API — sprawdź parametry pogody i komunikaty ośrodków poniżej."

    resorts_lines = []
    for r in resorts:
        parts = []
        if r["lifts_total"] > 0:
            parts.append(f"koleje {r['lifts_open']}/{r['lifts_total']}")
        if r["slopes_total"] > 0:
            parts.append(f"trasy {r['slopes_open']}/{r['slopes_total']}")
        detail = ", ".join(parts) if parts else r["note"]
        resorts_lines.append(f"- {r['name']}: {detail}")
    resorts_summary = "\n".join(resorts_lines)

    traffic_line = "brak danych"
    if beskidzka_traffic.get("current_speed") is not None:
        traffic_line = (
            f"{beskidzka_traffic['label']} "
            f"(śr. {beskidzka_traffic['current_speed']} km/h przy normie {beskidzka_traffic['free_flow_speed']} km/h)"
        )

    prompt = f"""
Jesteś lokalnym przewodnikiem i koordynatorem narciarskim w Szczyrku.
Aktualny czas: {now_pl.strftime('%A, %H:%M')}.

Dane pogodowe:
- Centrum (470 m): temp {center['temp']}°C (odczuwalna {center['feels']}°C), {center['desc']}, wiatr {center['wind']} km/h.
- Skrzyczne (1257 m): temp {summit['temp']}°C (odczuwalna {summit['feels']}°C), {summit['desc']}, wiatr {summit['wind']} km/h, porywy do {summit['gusts']} km/h.
- Prognoza 24h na górze: min. temp {summit['temp_min']}°C.

Ruch na ul. Beskidzkiej (DW942): {traffic_line}.

Status ośrodków narciarskich:
{resorts_summary}

Napisz MAKSYMALNIE 2 krótkie, konkretne zdania po polsku dla narciarza sprawdzającego warunki na telefonie.
Zasady:
- Zero przywitań typu "Cześć" czy "Dzień dobry".
- W pierwszym zdaniu wskaż największe ryzyko lub kluczowy warunek (wiatr na szczycie >40 km/h, korek na Beskidzkiej, mróz/mgła) oraz realny stan otwarcia ośrodków.
- W drugim zdaniu podaj jedną konkretną, praktyczną radę (np. jak się ubrać, który parking/ośrodek wybrać albo na co uważać).
- Opieraj się wyłącznie na powyższych danych, nic nie zmyślaj.
""".strip()

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    payload = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 150}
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
    prev_data = load_previous_data()
    c_data, s_data = fetch_weather_both()

    if c_data and s_data:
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
    else:
        print("[WEATHER] Open-Meteo niedostępne (429) — używam ostatnich danych pogodowych z data.json.")
        center = prev_data.get("weather_center") or {
            "temp": 0, "feels": 0, "wind": 0, "gusts": 0, "desc": "brak danych", "temp_min": 0
        }
        summit = prev_data.get("weather_summit") or {
            "temp": 0, "feels": 0, "wind": 0, "gusts": 0, "desc": "brak danych", "temp_min": 0
        }
        summit_forecast = prev_data.get("summit_forecast") or []

    wind_alert = None
    if summit["gusts"] >= 45:
        wind_alert = (
            f"Silny wiatr na Skrzycznem (porywy do {summit['gusts']} km/h) — "
            "możliwe wstrzymanie kolei linowych i gondoli. Sprawdź komunikaty ośrodków."
        )

    beskidzka_traffic = fetch_beskidzka_traffic()
    smr_res, cos_lifts_fallback = parse_smr_full()
    cos_res = parse_cos_berg_full(cos_lifts_fallback)
    bsa_res = parse_bsa_full()
    resorts = [smr_res, cos_res, bsa_res]

    ai_verdict = generate_ai_verdict(center, summit, resorts, beskidzka_traffic, now_pl)

    output = {
        "updated_at": now_pl.strftime("%H:%M"),
        "updated_iso": now_pl.isoformat(),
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
                "name": "Centrum Przesiadkowe Skalite",
                "address": "ul. Kampingowa 5 • start darmowego Skibusa",
                "price_type": "free",
                "zone": "free",
                "badge": "Bezpłatny",
                "url": "https://www.google.com/maps/search/?api=1&query=Centrum+Przesiadkowe+Skalite+Szczyrk"
            },
            {
                "name": "SMR P1 / P2 — Gondola",
                "address": "ul. Salmopolska 53B • darmowy 17–22 • EV 60 kW",
                "price_type": "paid",
                "zone": "smr",
                "badge": "Płatny (dzień)",
                "url": "https://www.google.com/maps/search/?api=1&query=Szczyrk+Gondola+Parking+Salmopolska+53B"
            },
            {
                "name": "SMR P3 — Czyrna",
                "address": "ul. Narciarska 10 • blisko tras z Czyrnej",
                "price_type": "paid",
                "zone": "smr",
                "badge": "Płatny",
                "url": "https://www.google.com/maps/search/?api=1&query=Parking+P3+Czyrna+Narciarska+10+Szczyrk"
            },
            {
                "name": "SMR P5 — Solisko",
                "address": "ul. Salmopolska 117 • przy kanapach B1/B2",
                "price_type": "paid",
                "zone": "smr",
                "badge": "Płatny",
                "url": "https://www.google.com/maps/search/?api=1&query=Szczyrk+Solisko+Parking+Salmopolska+117"
            },
            {
                "name": "COS Skrzyczne (Dolna stacja B3)",
                "address": "ul. Myśliwska 45 / Dębowa • parkingi prywatne",
                "price_type": "paid",
                "zone": "cos_bsa",
                "badge": "Płatne",
                "url": "https://www.google.com/maps/search/?api=1&query=Kolej+Linowa+Skrzyczne+Mysliwska+45+Szczyrk"
            },
            {
                "name": "Beskid Sport Arena (Biła)",
                "address": "ul. Grzybowa 1 • 5 placów (~400 miejsc)",
                "price_type": "free",
                "zone": "cos_bsa",
                "badge": "Bezpłatny",
                "url": "https://www.google.com/maps/search/?api=1&query=Beskid+Sport+Arena+Szczyrk+Parking"
            },
            {
                "name": "Przełęcz Salmopolska / Biały Krzyż",
                "address": "DW942 • Biały Krzyż i szlaki na Malinowską",
                "price_type": "paid",
                "zone": "cos_bsa",
                "badge": "Mieszany",
                "url": "https://www.google.com/maps/search/?api=1&query=Przelecz+Salmopolska+Bialy+Krzyz+Parking"
            }
        ]
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"Zapisano data.json o {output['updated_at']}")


if __name__ == "__main__":
    main()
