const API = "/api/v1";
const grid = document.querySelector("#grid");
const statusEl = document.querySelector("#status");
const titleEl = document.querySelector("#catalogTitle");
const authButton = document.querySelector("#authOpen");
const detailsDialog = document.querySelector("#details");
const regionCode = "DE";
const tabs = [...document.querySelectorAll(".nav-tab")];
let currentKind = "movie";
let searchQuery = "";

const poster = path => path ? `https://image.tmdb.org/t/p/w500${path}` : "";
function showDetails(item) {
  const kind = item.media_type === "tv" || currentKind === "tv" ? "tv" : "movie";
  const id = Number(item.id);
  if (!Number.isSafeInteger(id) || id < 1) return;
  const body = document.querySelector("#detailsBody");
  body.textContent = "Загрузка информации…";
  detailsDialog.showModal();
  fetch(API + "/catalog/detail?kind=" + kind + "&id=" + id)
    .then(async response => {
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Не удалось загрузить информацию");
      body.replaceChildren();
      const wrap = document.createElement("div"); wrap.className = "detail-layout";
      if (data.backdrop_path || data.poster_path) {
        const image = document.createElement("img"); image.className = "detail-poster";
        image.src = poster(data.backdrop_path || data.poster_path); image.alt = data.title || data.name || "Постер";
        wrap.append(image);
      }
      const info = document.createElement("div");
      const heading = document.createElement("h2"); heading.textContent = data.title || data.name || "Без названия";
      const overview = document.createElement("p"); overview.textContent = data.overview || "Описание пока отсутствует.";
      const meta = document.createElement("p");
      const year = (data.release_date || data.first_air_date || "").slice(0, 4);
      const rating = data.vote_average ? "★ " + Number(data.vote_average).toFixed(1) : "";
      const genres = Array.isArray(data.genres) ? data.genres.map(g => g.name).join(" · ") : "";
      meta.textContent = [year, rating, genres].filter(Boolean).join("  •  ");
      info.append(heading, meta, overview);
      const providers = document.createElement("section");
      providers.className = "provider-section";
      const providerTitle = document.createElement("h3");
      providerTitle.textContent = "Бесплатный просмотр";
      const providerStatus = document.createElement("p");
      providerStatus.textContent = "Проверяем доступность в регионе " + regionCode + "…";
      const providerDirectory = document.createElement("div");
      providerDirectory.className = "provider-directory";
      providers.append(providerTitle, providerStatus, providerDirectory);
      fetch(API + "/sources/free?region=" + encodeURIComponent(regionCode))
        .then(async response => {
          const result = await response.json();
          if (!response.ok) throw new Error("Каталог источников недоступен");
          const heading = document.createElement("h4");
          heading.textContent = "Бесплатные официальные каталоги";
          providerDirectory.append(heading);
          (result.sources || []).forEach(source => {
            const link = document.createElement("a");
            link.className = "provider-link";
            link.href = source.url;
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            link.textContent = source.name + " · " + source.access;
            providerDirectory.append(link);
          });
          const note = document.createElement("small");
          note.textContent = result.notice || "Доступность зависит от региона и прав на конкретный контент.";
          providerDirectory.append(note);
        })
        .catch(() => {
          providerDirectory.textContent = "Не удалось загрузить каталог бесплатных источников.";
        });
      info.append(providers);
      const archiveSection = document.createElement("section");
      archiveSection.className = "provider-section archive-section";
      const archiveTitle = document.createElement("h3");
      archiveTitle.textContent = "Бесплатное видео в CINORA";
      const archiveWarning = document.createElement("p");
      archiveWarning.className = "license-warning";
      archiveWarning.textContent = "Контент предоставлен официальными бесплатными источниками. Если источник не прошёл проверку лицензии, контент не отображается";
      const archiveStatus = document.createElement("p");
      archiveStatus.textContent = "Ищем фильмы с подтверждённой открытой лицензией в Internet Archive…";
      const archiveFilters = document.createElement("form");
      archiveFilters.className = "archive-filters";
      const yearFilter = document.createElement("input");
      yearFilter.type = "number";
      yearFilter.min = "1880";
      yearFilter.max = "2100";
      yearFilter.placeholder = "Год";
      yearFilter.setAttribute("aria-label", "Год выпуска");
      const genreFilter = document.createElement("input");
      genreFilter.type = "text";
      genreFilter.maxLength = 60;
      genreFilter.placeholder = "Жанр / тема";
      genreFilter.setAttribute("aria-label", "Жанр или тема");
      const qualityFilter = document.createElement("select");
      qualityFilter.setAttribute("aria-label", "Минимальное качество в метаданных");
      [["any", "Любое качество"], ["480", "От 480p"], ["720", "От 720p"], ["1080", "От 1080p"]]
        .forEach(([value, label]) => {
          const option = document.createElement("option");
          option.value = value;
          option.textContent = label;
          qualityFilter.append(option);
        });
      const filterButton = document.createElement("button");
      filterButton.type = "submit";
      filterButton.textContent = "Применить";
      archiveFilters.append(yearFilter, genreFilter, qualityFilter, filterButton);
      const archiveResults = document.createElement("div");
      archiveResults.className = "archive-results";
      const player = document.createElement("div");
      player.className = "cinora-player";
      archiveSection.append(archiveTitle, archiveWarning, archiveFilters, archiveStatus, archiveResults, player);
      info.append(archiveSection);
      wrap.append(info); body.append(wrap);

      async function loadArchiveResults() {
        archiveStatus.textContent = "Проверяем источник и лицензию…";
        archiveResults.replaceChildren();
        player.replaceChildren();
        const params = new URLSearchParams({ q: data.title || data.name || "" });
        if (yearFilter.value) params.set("year", yearFilter.value);
        if (genreFilter.value.trim()) params.set("genre", genreFilter.value.trim());
        if (qualityFilter.value !== "any") params.set("quality", qualityFilter.value);
        try {
          const response = await fetch(API + "/public-domain/search?" + params.toString());
          const result = await response.json();
          if (!response.ok) throw new Error(result.detail || "Поиск архива недоступен");
          if (!Array.isArray(result.results) || !result.results.length) {
            archiveStatus.textContent = "Подходящих видео с разрешённой лицензией и выбранными фильтрами не найдено.";
            return;
          }
          archiveStatus.textContent = "Найдено: " + result.results.length + ". Воспроизведение выполняется официальным плеером источника.";
          result.results.forEach(item => {
            const card = document.createElement("article");
            card.className = "archive-result";
            const play = document.createElement("button");
            play.type = "button";
            play.className = "archive-play";
            const qualities = Array.isArray(item.quality) ? item.quality.join(", ") : "качество источника";
            play.textContent = "▶ " + item.title + (item.year ? " (" + item.year + ")" : "") + " · " + qualities;
            play.addEventListener("click", () => {
              let stream;
              try { stream = new URL(item.stream_url); } catch { return; }
              if (stream.protocol !== "https:" || stream.hostname !== "archive.org" || !stream.pathname.startsWith("/embed/")) {
                archiveStatus.textContent = "Источник не прошёл проверку адреса воспроизведения.";
                return;
              }
              player.replaceChildren();
              const frame = document.createElement("iframe");
              frame.src = stream.href;
              frame.title = "Официальное воспроизведение: " + item.title;
              frame.allow = "autoplay; fullscreen; picture-in-picture";
              frame.allowFullscreen = true;
              frame.referrerPolicy = "strict-origin-when-cross-origin";
              player.append(frame);
              const source = document.createElement("a");
              source.href = item.source_url;
              source.target = "_blank";
              source.rel = "noopener noreferrer";
              source.textContent = "Открыть страницу источника";
              const license = document.createElement("a");
              license.href = item.license_url;
              license.target = "_blank";
              license.rel = "noopener noreferrer";
              license.textContent = "Условия лицензии";
              player.append(source, license);
              const qualityNote = document.createElement("small");
              qualityNote.textContent = "Доступные варианты качества указаны по метаданным. Фактическое качество и выбор потока контролирует плеер Internet Archive.";
              player.append(qualityNote);
            });
            const meta = document.createElement("p");
            meta.className = "archive-result-meta";
            meta.textContent = [
              item.source_name,
              item.year,
              Array.isArray(item.language) ? item.language.join(", ") : "",
              Array.isArray(item.genres) ? item.genres.slice(0, 3).join(", ") : ""
            ].filter(Boolean).join(" · ");
            const licenseLink = document.createElement("a");
            licenseLink.href = item.license_url;
            licenseLink.target = "_blank";
            licenseLink.rel = "noopener noreferrer";
            licenseLink.textContent = "Лицензия: " + item.license;
            card.append(play, meta, licenseLink);
            archiveResults.append(card);
          });
        } catch (error) {
          archiveStatus.textContent = error.message || "Архив временно недоступен.";
        }
      }
      archiveFilters.addEventListener("submit", event => {
        event.preventDefault();
        loadArchiveResults();
      });
      loadArchiveResults();
      try {
        const response = await fetch(API + "/tmdb/" + kind + "/" + id + "/watch/providers");
        const providerData = await response.json();
        if (!response.ok) throw new Error("Не удалось получить список площадок");
        const region = providerData.results && providerData.results[regionCode];
        const freeItems = region ? (region.free || []) : [];
        const adItems = region ? (region.ads || []) : [];
        const entries = [...freeItems, ...adItems];
        const unique = [...new Map(entries.map(item => [item.provider_id, item])).values()];
        providerStatus.textContent = "";
        if (!unique.length) {
          providerStatus.textContent = "TMDB не указал бесплатные площадки для этого региона.";
        } else {
          unique.forEach(item => {
            const link = document.createElement("a");
            link.className = "provider-link";
            const providerName = String(item.provider_name || "");
            const providerDomains = [
              [/plex/i, "watch.plex.tv"],
              [/pluto/i, "pluto.tv"],
              [/netzkino/i, "netzkino.de"],
              [/arte/i, "arte.tv"],
              [/ard/i, "ardmediathek.de"],
              [/zdf/i, "zdf.de"],
              [/filmfriend/i, "filmfriend.de"],
              [/internet archive/i, "archive.org"]
            ];
            const matchedProvider = providerDomains.find(([pattern]) => pattern.test(providerName));
            const titleForSearch = data.title || data.name || "";
            link.href = matchedProvider
              ? "https://www.google.com/search?q=" + encodeURIComponent("site:" + matchedProvider[1] + " " + titleForSearch)
              : (region.link || "https://www.themoviedb.org/");
            link.target = "_blank";
            link.rel = "noopener noreferrer";
            link.textContent = "Найти " + providerName + " · " + (freeItems.some(x => x.provider_id === item.provider_id) ? "бесплатно" : "с рекламой");
            providers.append(link);
          });
          const note = document.createElement("small");
          note.textContent = "Доступность и качество зависят от страны и самой площадки.";
          providers.append(note);
        }
      } catch {
        providerStatus.textContent = "Список площадок временно недоступен.";
      }
    })
    .catch(error => { body.textContent = error.message; });
}
document.querySelector("#detailsClose").addEventListener("click", () => detailsDialog.close());
detailsDialog.addEventListener("click", event => { if (event.target === detailsDialog) detailsDialog.close(); });
async function refreshAccount() {
  const token = localStorage.getItem("cinora_token");
  if (!token) { authButton.textContent = "Войти"; return; }
  try {
    const response = await fetch(API + "/me", { headers: { Authorization: "Bearer " + token } });
    if (!response.ok) throw new Error("Сессия истекла");
    const user = await response.json(); authButton.textContent = user.email || "Аккаунт"; authButton.title = "Нажмите, чтобы выйти";
  } catch { localStorage.removeItem("cinora_token"); authButton.textContent = "Войти"; authButton.title = ""; }
}


function card(item) {
  const title = item.title || item.name || "Без названия";
  const date = (item.release_date || item.first_air_date || "").slice(0, 4);
  const el = document.createElement("article");
  el.className = "tile";
  const img = document.createElement("img");
  img.alt = title;
  img.loading = "lazy";
  img.src = poster(item.poster_path);
  img.onerror = () => {
    const fallback = document.createElement("div");
    fallback.className = "fallback";
    fallback.textContent = "CINORA";
    img.replaceWith(fallback);
  };
  const h = document.createElement("h3");
  h.textContent = title;
  const p = document.createElement("p");
  p.textContent = date;
  el.append(img, h, p);
  el.tabIndex = 0;
  el.setAttribute("role", "button");
  el.setAttribute("aria-label", "Подробнее: " + title);
  const open = () => showDetails(item);
  el.addEventListener("click", open);
  el.addEventListener("keydown", event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); open(); } });
  return el;
}

async function loadCatalog() {
  const kindLabel = currentKind === "movie" ? "фильмы" : "сериалы";
  titleEl.textContent = searchQuery ? "Результаты поиска" : `Популярные ${kindLabel}`;
  statusEl.textContent = "Загрузка…";
  grid.replaceChildren();
  const url = searchQuery
    ? `${API}/catalog/search?q=${encodeURIComponent(searchQuery)}&kind=${currentKind}`
    : `${API}/catalog/trending?kind=${currentKind}`;
  try {
    const response = await fetch(url);
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Ошибка API");
    const results = Array.isArray(data.results) ? data.results : [];
    grid.replaceChildren(...results.map(card));
    statusEl.textContent = `Найдено: ${results.length}`;
    if (!results.length) statusEl.textContent = "Ничего не найдено";
  } catch (error) {
    statusEl.textContent = error.message || "Не удалось загрузить каталог";
  }
}

tabs.forEach(tab => {
  tab.addEventListener("click", () => {
    currentKind = tab.dataset.kind;
    searchQuery = "";
    document.querySelector("#query").value = "";
    tabs.forEach(item => item.classList.toggle("active", item === tab));
    loadCatalog();
  });
});

document.querySelector("#search").addEventListener("submit", event => {
  event.preventDefault();
  searchQuery = document.querySelector("#query").value.trim();
  if (searchQuery) loadCatalog();
});

const dialog = document.querySelector("#auth");
let register = false;
document.querySelector("#authOpen").addEventListener("click", () => {
  if (localStorage.getItem("cinora_token")) {
    if (confirm("Выйти из аккаунта CINORA?")) {
      localStorage.removeItem("cinora_token");
      authButton.textContent = "Войти";
      authButton.title = "";
    }
    return;
  }
  document.querySelector("#authMessage").textContent = "";
  dialog.showModal();
});
document.querySelector("#authClose").addEventListener("click", () => dialog.close());
dialog.addEventListener("click", event => {
  if (event.target === dialog) dialog.close();
});
document.querySelector("#toggleAuth").addEventListener("click", () => {
  register = !register;
  document.querySelector("#authTitle").textContent = register ? "Регистрация" : "Вход";
  document.querySelector("#authSubmit").textContent = register ? "Создать аккаунт" : "Войти";
  document.querySelector("#toggleAuth").textContent = register ? "Уже есть аккаунт? Войти" : "Создать аккаунт";
  document.querySelector("#password").autocomplete = register ? "new-password" : "current-password";
  document.querySelector("#authMessage").textContent = "";
});

document.querySelector("#authForm").addEventListener("submit", async event => {
  event.preventDefault();
  const message = document.querySelector("#authMessage");
  const submit = document.querySelector("#authSubmit");
  submit.disabled = true;
  message.textContent = "Проверка данных…";
  try {
    const response = await fetch(`${API}/auth/${register ? "register" : "login"}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: document.querySelector("#email").value,
        password: document.querySelector("#password").value
      })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Не удалось выполнить вход");
    localStorage.setItem("cinora_token", data.access_token);
    message.textContent = register ? "Аккаунт создан. Вы вошли в CINORA." : "Вы вошли в CINORA.";
    await refreshAccount();
    setTimeout(() => dialog.close(), 700);
  } catch (error) {
    message.textContent = error.message || "Ошибка соединения";
  } finally {
    submit.disabled = false;
  }
});

refreshAccount();
loadCatalog();
