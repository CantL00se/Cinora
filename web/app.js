const API = "/api/v1";
const grid = document.querySelector("#grid");
const statusEl = document.querySelector("#status");
const titleEl = document.querySelector("#catalogTitle");
const tabs = [...document.querySelectorAll(".nav-tab")];
let currentKind = "movie";
let searchQuery = "";

const poster = path => path ? `https://image.tmdb.org/t/p/w500${path}` : "";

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
    setTimeout(() => dialog.close(), 700);
  } catch (error) {
    message.textContent = error.message || "Ошибка соединения";
  } finally {
    submit.disabled = false;
  }
});

loadCatalog();
