<!DOCTYPE html>
<html lang="pl">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="theme-color" content="#020617">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
  <link rel="manifest" href="./manifest.json">
  <title>Szczyrk Live — Warunki, pogoda i parkingi na żywo</title>
  <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-slate-950 text-slate-100 min-h-screen font-sans antialiased">
  <div class="max-w-md mx-auto px-4 py-6 pb-12">
    <!-- Nagłówek -->
    <header class="flex items-center justify-between mb-4">
      <div>
        <h1 class="text-2xl font-bold tracking-tight text-white">Szczyrk<span class="text-sky-400">Live</span></h1>
        <p class="text-xs text-slate-400" id="season-label">Tryb Zima • Warunki na żywo</p>
      </div>
      <div class="flex items-center gap-2 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-full">
        <span class="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></span>
        <span class="text-xs font-medium text-slate-300" id="updated-at">--:--</span>
      </div>
    </header>

    <!-- Alert wiatrowy (widoczny tylko przy silnym wietrze) -->
    <div id="wind-alert-box" class="hidden bg-amber-950/50 border border-amber-600/60 rounded-2xl p-3.5 mb-4">
      <p class="text-xs font-semibold text-amber-300 mb-0.5">⚠️ Alert wiatrowy</p>
      <p id="wind-alert-text" class="text-xs text-amber-100 leading-relaxed"></p>
    </div>

    <!-- Werdykt AI -->
    <section class="bg-gradient-to-br from-sky-900/60 to-slate-900 border border-sky-700/50 rounded-2xl p-4 mb-5 shadow-lg">
      <div class="flex items-center gap-2 mb-1.5">
        <span class="text-[11px] font-semibold uppercase tracking-wider text-sky-300">Werdykt AI</span>
      </div>
      <p id="ai-verdict" class="text-sm leading-relaxed text-slate-100">
        Ładowanie aktualnych warunków dla Szczyrku i Skrzycznego...
      </p>
    </section>

    <!-- Pogoda: Góra vs Dół -->
    <section class="grid grid-cols-2 gap-3 mb-5">
      <div class="bg-slate-900 border border-slate-800 rounded-2xl p-4">
        <p class="text-xs text-slate-400 mb-1">Centrum (470 m)</p>
        <div class="text-3xl font-bold text-white" id="center-temp">--°C</div>
        <p class="text-xs text-sky-300 mt-1" id="center-desc">--</p>
        <p class="text-[11px] text-slate-400 mt-2 leading-relaxed">
          Odczuwalna: <span id="center-feels" class="text-slate-200">--°C</span><br>
          Wiatr: <span id="center-wind" class="text-slate-200">-- km/h</span><br>
          Min. 24h: <span id="center-min" class="text-slate-200">--°C</span>
        </p>
      </div>

      <div class="bg-slate-900 border border-slate-800 rounded-2xl p-4">
        <p class="text-xs text-slate-400 mb-1">Skrzyczne (1257 m)</p>
        <div class="text-3xl font-bold text-white" id="summit-temp">--°C</div>
        <p class="text-xs text-sky-300 mt-1" id="summit-desc">--</p>
        <p class="text-[11px] text-slate-400 mt-2 leading-relaxed">
          Odczuwalna: <span id="summit-feels" class="text-slate-200">--°C</span><br>
          Porywy: <span id="summit-gusts" class="text-amber-300 font-medium">-- km/h</span><br>
          Śnieg 24h: <span id="summit-snow" class="text-sky-300 font-medium">-- cm</span>
        </p>
      </div>
    </section>

    <!-- Ośrodki / Wyciągi i kamery -->
    <section class="bg-slate-900 border border-slate-800 rounded-2xl p-4 mb-4">
      <h2 class="text-sm font-semibold text-white mb-3">Ośrodki, trasy i kamery</h2>
      <div id="resorts-list" class="space-y-2.5 text-sm"></div>
    </section>

    <!-- Dojazd i korki -->
    <section class="bg-slate-900 border border-slate-800 rounded-2xl p-4 mb-4">
      <h2 class="text-sm font-semibold text-white mb-3">Dojazd</h2>
      <div id="traffic-list" class="space-y-2 text-sm"></div>
    </section>

    <!-- Parkingi -->
    <section class="bg-slate-900 border border-slate-800 rounded-2xl p-4 mb-4">
      <h2 class="text-sm font-semibold text-white mb-3">Szybka nawigacja na parking</h2>
      <div id="parkings-list" class="grid grid-cols-1 gap-2"></div>
    </section>

    <!-- Ratownictwo w górach (GOPR) -->
    <section class="bg-red-950/30 border border-red-900/50 rounded-2xl p-3.5 mb-4 flex items-center justify-between">
      <div>
        <p class="text-xs font-semibold text-red-300">Wypadek w górach? GOPR</p>
        <p class="text-[11px] text-slate-400">601 100 300 lub aplikacja Ratunek</p>
      </div>
      <a href="tel:985"
         class="bg-red-600 hover:bg-red-500 text-white text-xs font-bold px-3.5 py-2 rounded-xl transition whitespace-nowrap">
        Zadzwoń: 985
      </a>
    </section>

    <!-- Miejsce na przyszłych partnerów -->
    <section class="bg-slate-900/60 border border-dashed border-slate-700 rounded-2xl p-4 mb-5 text-center">
      <p class="text-xs text-slate-400">Masz domek, wypożyczalnię lub szkółkę w Szczyrku?</p>
      <a href="mailto:kontakt@szczyrklive.pl?subject=Wspolpraca%20Szczyrk%20Live"
         class="inline-block text-xs text-sky-400 hover:text-sky-300 mt-1.5 font-medium transition">
        Dodaj swoje miejsce na stronie →
      </a>
    </section>

    <!-- Wskazówka PWA -->
    <p class="text-center text-[11px] text-slate-400 mb-5">
      💡 Tip: Kliknij „Udostępnij → Dodaj do ekranu początkowego”, aby mieć SzczyrkLive jako ikonę aplikacji.
    </p>

    <!-- Stopka prawna -->
    <footer class="text-center text-[11px] text-slate-500 leading-relaxed space-y-1">
      <p>Niezależny serwis informacyjny. Dane pogodowe: Open-Meteo.</p>
      <p>Podsumowanie warunków generowane automatycznie przez AI na podstawie surowych danych — ma charakter pomocniczy. Przed wyjściem na stok sprawdź oficjalne komunikaty ośrodków.</p>
    </footer>
  </div>

  <script>
    async function loadData() {
      try {
        const res = await fetch(`./data.json?t=${Date.now()}`);
        if (!res.ok) throw new Error('Błąd ładowania data.json');
        const data = await res.json();

        document.getElementById('updated-at').textContent = data.updated_at ? `Dziś, ${data.updated_at}` : '--:--';
        document.getElementById('season-label').textContent =
          data.season === 'summer' ? 'Tryb Lato • Szlaki i rowery' : 'Tryb Zima • Warunki na żywo';
        document.getElementById('ai-verdict').textContent = data.ai_verdict || 'Brak komunikatu.';

        const alertBox = document.getElementById('wind-alert-box');
        if (data.wind_alert) {
          document.getElementById('wind-alert-text').textContent = data.wind_alert;
          alertBox.classList.remove('hidden');
        } else {
          alertBox.classList.add('hidden');
        }

        if (data.weather_center) {
          document.getElementById('center-temp').textContent = `${data.weather_center.temp}°C`;
          document.getElementById('center-desc').textContent = data.weather_center.desc;
          document.getElementById('center-feels').textContent = `${data.weather_center.feels}°C`;
          document.getElementById('center-wind').textContent = `${data.weather_center.wind} km/h`;
          document.getElementById('center-min').textContent =
            data.weather_center.temp_min !== undefined ? `${data.weather_center.temp_min}°C` : '--°C';
        }

        if (data.weather_summit) {
          document.getElementById('summit-temp').textContent = `${data.weather_summit.temp}°C`;
          document.getElementById('summit-desc').textContent = data.weather_summit.desc;
          document.getElementById('summit-feels').textContent = `${data.weather_summit.feels}°C`;
          document.getElementById('summit-gusts').textContent = `${data.weather_summit.gusts} km/h`;
          document.getElementById('summit-snow').textContent =
            data.weather_summit.snow_24h !== undefined ? `${data.weather_summit.snow_24h} cm` : '-- cm';
        }

        const resortsEl = document.getElementById('resorts-list');
        resortsEl.innerHTML = (data.resorts || []).map(r => `
          <a href="${r.url}" target="_blank" rel="noopener noreferrer"
             class="flex items-center justify-between border-b border-slate-800/80 pb-2.5 last:border-0 last:pb-0 hover:opacity-80 transition">
            <span class="flex items-center gap-2 text-slate-200 font-medium">
              <span class="w-2 h-2 rounded-full bg-emerald-400"></span>
              ${r.name}
            </span>
            <span class="text-xs px-2.5 py-1 rounded-full bg-sky-900/50 border border-sky-700/40 text-sky-300 font-medium whitespace-nowrap">
              ${r.note} →
            </span>
          </a>
        `).join('');

        const trafficEl = document.getElementById('traffic-list');
        trafficEl.innerHTML = (data.traffic || []).map(t => `
          <a href="${t.url}" target="_blank" rel="noopener noreferrer"
             class="flex items-center justify-between border-b border-slate-800/60 pb-2 last:border-0 last:pb-0 hover:opacity-80 transition">
            <span class="text-slate-300 text-xs sm:text-sm">${t.route}</span>
            <span class="text-xs font-medium text-amber-300 whitespace-nowrap ml-2">${t.time} →</span>
          </a>
        `).join('');

        const parkingsEl = document.getElementById('parkings-list');
        parkingsEl.innerHTML = (data.parkings || []).map(p => `
          <a href="${p.url}" target="_blank" rel="noopener noreferrer"
             class="flex items-center justify-between bg-slate-800/70 hover:bg-slate-800 border border-slate-700/60 rounded-xl px-3.5 py-2.5 transition">
            <span class="text-sm font-medium text-white">${p.name}</span>
            <span class="text-xs text-emerald-400 font-medium">Prowadź →</span>
          </a>
        `).join('');
      } catch (err) {
        document.getElementById('ai-verdict').textContent =
          'Nie udało się wczytać danych na żywo. Odśwież stronę za chwilę.';
        console.error(err);
      }
    }

    loadData();
  </script>
</body>
</html>
