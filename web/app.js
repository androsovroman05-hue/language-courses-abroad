"use strict";
const $ = (s) => document.querySelector(s),
  modal = $("#modal");
const S = {
  page: "catalog",
  filter: {},
  tab: "all",
  list: [],
  compare: [],
  fav: [],
  bookings: [],
  archive: false,
  search: "",
};
const manager = () => S.user?.role === "manager";
const demo = () => S.demo && S.user?.email === S.user.role + "@example.test";
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
const ico = (k, n = 18) =>
  `<svg class="icon" width="${n}" height="${n}" aria-hidden="true"><use href="/icons.svg#${k}"></use></svg>`;
const brand = `<button class="brand" data-a="catalog"><img src="/mark.svg" width="39" alt=""><b>Lingua<span>Port</span></b></button>`;
const eur = (n) => Number(n).toLocaleString("ru-RU") + " €";
const pl = (n, a, b, c) =>
  n + " " + (n % 100 >= 11 && n % 100 <= 14 ? c : n % 10 === 1 ? a : n % 10 >= 2 && n % 10 <= 4 ? b : c);
const weeks = (n) => pl(n, "неделя", "недели", "недель");
const date = (v, year = false) =>
  new Date(v + "T12:00:00")
    .toLocaleDateString("ru-RU", { day: "numeric", month: "short", ...(year ? { year: "numeric" } : {}) })
    .replace(" г.", "");
const period = (g) => date(g.start, g.start.slice(0, 4) !== g.end.slice(0, 4)) + " — " + date(g.end, true);
const status = {
  pending: "На рассмотрении",
  confirmed: "Подтверждена",
  cancelled: "Отменена",
  declined: "Отклонена",
};
const badge = (k) => `<span class="badge ${k}">${status[k]}</span>`;
const data = (form) => Object.fromEntries(new FormData(form));
const button = (a, title, glyph = "", id = "", cls = "btn") =>
  `<button type="button" class="${cls}" data-a="${a}" data-id="${id}">${glyph ? ico(glyph) : ""}${esc(title)}</button>`;
const iconButton = (a, glyph, title, id = "", cls = "ib", n = 19) =>
  `<button type="button" data-a="${a}" data-id="${id}" class="${cls}" aria-label="${esc(title)}" title="${esc(title)}">${ico(glyph, n)}</button>`;
const options = (items, selected, empty = "") =>
  (empty ? `<option value="">${empty}</option>` : "") +
  items
    .map((o) => {
      const [key, val] = Array.isArray(o) ? o : [o, o];
      return `<option value="${esc(key)}" ${String(selected) === String(key) ? "selected" : ""}>${esc(val)}</option>`;
    })
    .join("");
const field = (key, label, value = "", opts = "required", holder = "") =>
  `<label>${label}<input name="${key}" value="${esc(value)}" placeholder="${esc(holder)}" ${opts}></label>`;
const sel = (key, label, values, selected, empty = "") =>
  `<label>${label}<select name="${key}">${options(values, selected, empty)}</select></label>`;
const failBox = '<div class="error" role="alert"></div>';
const empty = (title, body, action = "") =>
  `<div class="empty">${ico("compass", 38)}<h2>${title}</h2><p>${body}</p>${action}</div>`;
let toastTimer,
  revision = 0;
function notice(msg) {
  clearTimeout(toastTimer);
  $("#toast").textContent = msg;
  $("#toast").hidden = false;
  toastTimer = setTimeout(() => ($("#toast").hidden = true), 3200);
}
function show(title, html, wide = false) {
  modal.className = wide ? "wide" : "";
  modal.innerHTML = `<div class="mh"><h2 id="modalName">${esc(title)}</h2>${iconButton("close", "x", "Закрыть")}</div>${failBox}<div class="inside">${html}</div>`;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
function error(e) {
  const el = modal.open ? $("#modal .error") : $("#app .error");
  if (el) {
    el.textContent = e.message;
    el.scrollIntoView({ block: "nearest" });
  } else notice(e.message);
}
async function api(url, method = "GET", body) {
  let r;
  try {
    r = await fetch("/api/" + url, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw Error("Нет связи с сервером. Проверьте запуск приложения.");
  }
  const value = await r.json();
  if (!r.ok) {
    if (r.status === 401 && S.user) {
      S.user = null;
      modal.close();
      showLogin();
    }
    throw Error(value.error || "Ошибка запроса");
  }
  return value;
}
function showLogin(reg = false) {
  $("#header").innerHTML = "";
  $("#footer").innerHTML = "";
  $("#app").innerHTML =
    `<div class="welcome"><form class="stack" id="login">${brand.replace("data-a=", 'type="button" data-a=')}<h1>${S.setup ? "Первый запуск" : reg ? "Регистрация" : "Вход"}</h1>
 <p>${S.setup ? "Первый аккаунт будет управлять каталогом и заявками. Остальные пользователи смогут бронировать места." : reg ? "Создайте аккаунт студента." : "Введите почту и пароль от своего аккаунта."}</p>
 ${reg ? field("name", "Имя и фамилия", "", "required maxlength=50 autocomplete=name") : ""}
 ${field("email", "Электронная почта", "", "type=email required autocomplete=email maxlength=120")}
 ${field("password", "Пароль", "", "type=password required minlength=8 maxlength=128 autocomplete=" + (reg ? "new-password" : "current-password"), "Не менее 8 символов")}
 ${failBox}<button class="btn primary" data-register="${reg}">${reg ? "Создать аккаунт" : "Войти"}</button>
 ${S.setup ? "" : button(reg ? "login" : "register", reg ? "Уже есть аккаунт" : "Зарегистрироваться", "", "", "link")}
 ${S.demo ? `<div class="pair">${button("demo", "Демо студента", "", "student")}${button("demo", "Демо менеджера", "", "manager")}</div>` : ""}</form></div>`;
}
async function start(auto = false) {
  Object.assign(S, await api("session"));
  if (!S.user && auto && S.demo && !localStorage.lpLogout)
    S.user = (await api("demo", "POST", { role: "student" })).user;
  if (!S.user) return showLogin(S.setup);
  localStorage.removeItem("lpLogout");
  S.fav = [];
  S.compare = [];
  S.filter = {};
  S.archive = false;
  S.search = "";
  S.tab = "all";
  await go(manager() ? "bookings" : "catalog");
}
function header() {
  const items = manager()
    ? [
        ["bookings", "Заявки", "clipboard-list"],
        ["catalog", "Управление курсами", "book-open"],
      ]
    : [
        ["catalog", "Курсы", "compass"],
        ["fav", "Избранное", "heart"],
        ["compare", "Сравнение", "columns-3"],
        ["bookings", "Мои брони", "ticket"],
      ];
  const initials = S.user.name
    .split(/\s+/)
    .slice(0, 2)
    .map((i) => i[0])
    .join("")
    .toUpperCase();
  $("#header").innerHTML = `<div class="wrap top">${brand}<nav>${items
    .map(([a, t, i]) => {
      const count = a === "fav" ? S.fav.length : a === "compare" ? S.compare.length : 0;
      return `<button type="button" data-a="${a}" class="${S.page === a ? "on" : ""}">${ico(i, 17)}${t}${count ? `<b>${count}</b>` : ""}</button>`;
    })
    .join("")}</nav>
 <button class="profile" data-a="profile" aria-label="Профиль и смена роли"><b>${esc(initials)}</b><span>${esc(S.user.name.split(" ")[0])}<small>${manager() ? "Менеджер" : "Студент"}${demo() ? " · Демо" : ""}</small></span>${ico("chevron-down", 16)}</button></div>`;
  $("#footer").innerHTML =
    `<span>LinguaPort · Учебный проект</span><span>Цены в евро за весь курс. Бронирование без оплаты.</span>${demo() ? button("demo", manager() ? "Войти как студент" : "Войти как менеджер", "arrow-left-right", manager() ? "student" : "manager", "link") : ""}`;
}
async function go(page) {
  if (!S.user) return;
  modal.close();
  S.page = page;
  S.search = "";
  S.tab = "all";
  S.archive = false;
  if (page === "catalog" || page === "fav") S.filter = {};
  window.scrollTo(0, 0);
  await refresh();
}
async function refresh() {
  const ticket = ++revision;
  if (S.page === "bookings") {
    const res = await api("bookings");
    if (ticket !== revision) return;
    S.bookings = res.bookings;
    header();
    bookingPage();
  } else if (S.page === "compare") {
    let rows = await Promise.all(
      S.compare.map(async (id) => {
        try {
          return await api("courses/" + id);
        } catch {
          return null;
        }
      }),
    );
    if (ticket !== revision) return;
    S.compare = rows.filter(Boolean).map((c) => c.id);
    header();
    comparison(rows.filter(Boolean));
  } else {
    const filters = { ...S.filter };
    if (S.page === "fav") filters.favorite = "1";
    if (S.archive) filters.archive = "1";
    const res = await api("courses?" + new URLSearchParams(filters));
    if (ticket !== revision) return;
    S.list = res.courses;
    S.months = res.months;
    S.fav = res.favorites;
    S.today = res.today;
    header();
    catalogPage();
  }
}
function hero() {
  const f = S.filter;
  const mo = S.months.map((m) => [
    m,
    new Date(m + "-01T12:00:00")
      .toLocaleDateString("ru-RU", { month: "long", year: "numeric" })
      .replace(" г.", ""),
  ]);
  function picker(name, label, glyph, rows, empty) {
    return `<label class="picker">${ico(glyph, 21)}<span>${label}<select name="${name}" aria-label="${label}">${options(rows, f[name], empty)}</select></span>${ico("chevron-down", 16)}</label>`;
  }
  return `<section class="hero"><h1>Языковые курсы<br><span>за рубежом</span></h1><p>Выберите программу, даты и забронируйте место в группе.</p>
 <form id="searchbar">
 <label class="picker">${ico("map-pin", 21)}<span>Направление<input name="q" type="search" value="${esc(f.q)}" placeholder="Город, страна или школа" maxlength="80" aria-label="Направление"></span></label>
 ${picker("language", "Язык", "languages", S.languages, "Любой язык")}
 ${picker("month", "Начало курса", "calendar-days", mo, "Любой месяц")}
 <button class="btn primary">${ico("search", 19)}Найти курсы</button></form></section>`;
}
function sortBox() {
  return `<label class="sort">${ico("arrow-down-up", 16)}<select id="sort" aria-label="Сортировка">${options(
    [
      ["default", "По умолчанию"],
      ["price", "Сначала дешевле"],
      ["expensive", "Сначала дороже"],
      ["date", "Ближайшие даты"],
      ["weeks", "Сначала короткие"],
    ],
    S.filter.sort,
  )}</select>${ico("chevron-down", 15)}</label>`;
}
function catalogPage() {
  const isFav = S.page === "fav",
    staff = manager();
  const f = S.filter;
  const chips = Object.entries(f).filter(([k, v]) => v && k !== "sort");
  const chip = ([k, v]) =>
    `<button class="chip" data-a="clear" data-id="${k}">${esc({ price: "До " + eur(v), weeks: "До " + weeks(v), seats: pl(Number(v), "место", "места", "мест") }[k] || v)}${ico("x", 14)}</button>`;
  $("#app").innerHTML = `${!isFav && !staff ? hero() : ""}<div class="heading ${staff || isFav ? "pad" : ""}">
 <h2>${staff ? "Программы" : isFav ? "Избранное" : "Каталог курсов"}<span class="count">${S.list.length}</span></h2>
 <div class="row">${staff ? button("archiveTab", S.archive ? "Активные" : "Архив", "archive") + button("create", "Добавить курс", "plus", "", "btn primary") : button("filters", "Фильтры", "sliders-horizontal") + sortBox()}</div></div>
 ${chips.length ? `<div class="chips">${chips.map(chip).join("")}${button("reset", "Сбросить всё", "", "", "link")}</div>` : ""}
 ${S.list.length ? `<section class="cards">${S.list.map(card).join("")}</section>` : empty(staff ? "Список пуст" : isFav && !chips.length ? "Пока нет доступных курсов в избранном" : "Таких курсов нет", staff ? "Добавьте программу или переключите раздел." : isFav && !chips.length ? "Отметьте понравившийся курс сердцем в каталоге." : "Измените запрос или уберите часть условий.", staff ? "" : chips.length ? button("reset", "Сбросить фильтры") : button("catalog", "К каталогу"))}`;
}
const compareButton = (c) =>
  iconButton(
    "compareOne",
    "columns-3",
    S.compare.includes(c.id) ? "Убрать из сравнения" : "Добавить к сравнению",
    c.id,
    "ib compare " + (S.compare.includes(c.id) ? "picked" : ""),
  );
function card(c) {
  const g = c.next;
  return `<article class="card">
 <div class="photo"><img alt="${esc(c.city)}" src="/photos/${c.location}.jpg"><span class="loc">${ico("map-pin", 14)}${esc(c.country)}</span>
 ${manager() ? "" : iconButton("heart", "heart", c.favorite ? "Убрать из избранного" : "В избранное", c.id, "ib heart " + (c.favorite ? "liked" : ""))}</div>
 <div class="body">
 <h3><button data-a="course" data-id="${c.id}" class="stretched">${esc(c.title)}</button></h3>
 <div class="school">${esc(c.school)}</div>
 <div class="spec"><span>${ico("chart-no-axes-column", 16)}${esc(c.level)}</span><span>${ico("clock-3", 16)}${weeks(c.weeks)}</span><span>${ico("book-open", 16)}${c.lessons} ур./нед.</span></div>
 <div class="start">${g ? ico("calendar-days", 16) + "С " + date(g.start, true) + `<span class="${g.free < 4 ? "last" : ""}">${pl(g.free, "место", "места", "мест")}</span>` : "Нет доступных групп"}</div>
 <div class="price"><strong>${eur(c.price)}</strong>${manager() ? "" : compareButton(c)}${button("course", manager() ? "Управление" : "Подробнее", "arrow-right", c.id, "btn more")}</div>
 </div></article>`;
}
function filters() {
  const f = S.filter;
  const countries = [...new Set(Object.values(S.locations).map((l) => l[1]))].sort((a, b) =>
    a.localeCompare(b, "ru"),
  );
  show(
    "Фильтры",
    `<form class="stack" id="filters">
 ${sel("country", "Страна", countries, f.country, "Все страны")}
 <div class="pair">${sel("level", "Уровень", S.levels, f.level, "Любой")}${sel(
   "seats",
   "Свободных мест",
   [
     [1, "От 1 места"],
     [2, "От 2 мест"],
     [3, "От 3 мест"],
     [4, "От 4 мест"],
   ],
   f.seats,
   "Любое количество",
 )}</div>
 <div class="pair">${field("price", "Цена за курс, до €", f.price, "type=number min=1 max=100000", "Любая")}${field("weeks", "Недель, до", f.weeks, "type=number min=1 max=52", "Любое число")}</div>
 <div class="row end">${button("reset", "Сбросить")}<button class="btn primary">Применить</button></div></form>`,
  );
}
function comparison(rows) {
  $("#app").innerHTML =
    `<div class="heading pad"><h2>Сравнение курсов</h2>${button("catalog", "В каталог", "arrow-left")}</div>` +
    (rows.length
      ? `<div class="scroll"><table class="comparison"><thead><tr><th>До трёх курсов</th>${rows.map((c) => `<th><img src="/photos/${c.location}.jpg" alt=""><div class="row"><b>${esc(c.title)}</b>${iconButton("compareOne", "x", "Убрать", c.id)}</div></th>`).join("")}</tr></thead><tbody>
 ${[
   ["Школа", (c) => c.school],
   ["Язык", (c) => c.language],
   ["Уровень", (c) => c.level],
   ["Длительность", (c) => weeks(c.weeks)],
   ["Уроков в неделю", (c) => c.lessons],
   ["Всего занятий", (c) => c.weeks * c.lessons],
   ["Стоимость", (c) => eur(c.price)],
   ["За неделю", (c) => eur(+(c.price / c.weeks).toFixed(2))],
   [
     "Даты начала",
     (c) =>
       c.groups
         .filter((g) => g.free && g.start > S.today)
         .map((g) => date(g.start, true))
         .join(", ") || "Набор закрыт",
   ],
 ]
   .map(([t, fn]) => `<tr><th>${t}</th>${rows.map((c) => `<td>${esc(fn(c))}</td>`).join("")}</tr>`)
   .join("")}
 <tr><th></th>${rows.map((c) => `<td>${button("course", "К программе", "arrow-right", c.id, "btn more")}</td>`).join("")}</tr></tbody></table></div>`
      : empty(
          "Добавьте курсы к сравнению",
          "Нажмите на значок с колонками рядом с ценой в каталоге.",
          button("catalog", "Выбрать курсы", "columns-3"),
        ));
}
function profile() {
  show(
    "Профиль",
    `<div class="stack"><div><h3>${esc(S.user.name)}</h3><p>${esc(S.user.email)}</p></div>
 <p>${manager() ? "Менеджер управляет программами и заявками всех студентов." : "Студент может бронировать места, отменять свои заявки и сохранять интересные программы."}</p>
 ${demo() ? `<div class="info">В деморежиме можно менять роль и проверять обе стороны бронирования.</div>${button("demo", manager() ? "Войти как студент" : "Войти как менеджер", "arrow-left-right", manager() ? "student" : "manager", "btn primary")}` : ""}
 ${button("logout", "Выйти из аккаунта", "log-out")}</div>`,
  );
}
function facts(c) {
  return `<div class="facts">${[
    ["languages", c.language],
    ["chart-no-axes-column", "Уровень " + c.level],
    ["clock", weeks(c.weeks)],
    ["book-open", pl(c.weeks * c.lessons, "занятие", "занятия", "занятий")],
  ]
    .map(([i, v]) => `<span>${ico(i, 17)}${esc(v)}</span>`)
    .join("")}</div>`;
}
async function course(id) {
  const c = await api("courses/" + id);
  S.active = c;
  const seats = Number(S.filter.seats || 1);
  const g =
    c.groups.find((x) => x.start > S.today && x.free >= seats && x.start.startsWith(S.filter.month || "")) ||
    c.groups.find((x) => x.free && x.start > S.today);
  const adminButtons = `<div class="stack"><strong>Группы и свободные места</strong>${c.groups.map((x) => `<div class="row spread"><span>${period(x)}</span><b>${x.free} из ${x.capacity}</b></div>`).join("")}
 <div class="total">За курс <strong>${eur(c.price)}</strong></div>
 ${c.archived ? button("delete", "Удалить из архива", "trash-2", id, "btn danger") : (c.editable ? button("edit", "Изменить курс", "pencil", id, "btn primary") : `<small>Есть история бронирования. Доступно добавление новых групп.</small>`) + button("addGroup", "Добавить группу", "plus", id)}
 ${button("archive", c.archived ? "Восстановить" : "В архив", c.archived ? "archive-restore" : "archive", id)}</div>`;
  const studentForm = `<form id="reserve" class="stack">
 <label>Даты обучения<select name="group_id" id="group">
 ${c.groups.map((x) => `<option value="${x.id}" ${x.id === g?.id ? "selected" : ""} ${!x.free || x.start <= S.today ? "disabled" : ""}>${period(x)}${!x.free || x.start <= S.today ? " · закрыто" : ""}</option>`).join("")}</select></label>
 <div id="availability"></div>
 <label>Количество мест<select name="seats" id="seats"></select></label>
 <label>Комментарий для школы<textarea rows="2" name="note" placeholder="Необязательно" maxlength="500"></textarea></label>
 <div class="total"><span id="formula"></span><strong id="total"></strong></div>
 <button class="btn primary" ${g ? "" : "disabled"}>${ico("ticket-check")}${g ? "Забронировать" : "Нет свободных мест"}</button>
 <small>Без оплаты. Места резервируются сразу, затем заявку проверяет менеджер.</small></form>`;
  show(
    c.title,
    `<div class="details"><div class="stack">
 <img class="cover" src="/photos/${c.location}.jpg" alt="${c.city}">
 <div><h3>${esc(c.school)}</h3><p>${ico("map-pin", 16)} ${c.city}, ${c.country}</p></div>
 ${facts(c)}<p class="desc">${esc(c.description)}</p><small>${c.lessons} занятий в неделю. Стоимость включает только обучение.</small>
 </div><div class="offer">${manager() ? adminButtons : studentForm}</div></div>`,
    true,
  );
  if (!manager() && g) reprice(seats);
}
function reprice(initial) {
  const c = S.active,
    g = c.groups.find((x) => x.id === Number($("#group").value));
  $("#availability").textContent = `Свободно ${g.free} из ${g.capacity} мест`;
  const seats = $("#seats"),
    n = initial || Number(seats.value) || 1;
  seats.innerHTML = options(
    Array.from({ length: Math.min(g.free, 4) }, (_, i) => i + 1),
    Math.min(n, g.free),
  );
  $("#formula").textContent = eur(c.price) + " × " + seats.value;
  $("#total").textContent = eur(c.price * Number(seats.value));
}
const future = (n = 1) => new Date(Date.parse(S.today) + n * 86400000).toISOString().slice(0, 10);
function groupRow(g = {}, single = false) {
  return `<div class="group">${field("start", "Дата начала", g.start || future(30), "type=date required min=" + future())}${field("capacity", "Мест", g.capacity ?? 10, "type=number required min=1 max=100")}${single ? "" : iconButton("removeGroup", "x", "Убрать дату")}</div>`;
}
function courseForm(c) {
  const l = Object.entries(S.locations).map(([v, [city, country]]) => [v, city + ", " + country]);
  show(
    c ? "Изменить курс" : "Новая программа",
    `<form class="stack" id="courseForm" data-id="${c?.id || ""}">
 <div class="pair">${field("title", "Название", c?.title, "required maxlength=90", "Разговорный английский")}${field("school", "Название школы", c?.school, "required maxlength=75")}</div>
 <div class="pair">${sel("location", "Город", l, c?.location)}${sel("language", "Язык", S.languages, c?.language)}</div>
 <div class="pair">${sel("level", "Уровень", S.levels, c?.level)}${field("price", "Цена за курс, €", c?.price, "required type=number min=1 max=100000")}</div>
 <div class="pair">${field("weeks", "Длительность, недель", c?.weeks || 2, "type=number required min=1 max=52")}${field("lessons", "Уроков в неделю", c?.lessons || 20, "type=number required min=1 max=60")}</div>
 <label>Программа<textarea name="description" rows="3" required maxlength="1500">${esc(c?.description)}</textarea></label>
 <div id="groups">${(c?.groups || [{}]).map((g) => groupRow(g)).join("")}</div>
 <div class="row spread">${button("another", "Ещё дата", "plus")}<button class="btn primary">${c ? "Сохранить" : "Опубликовать"}</button></div></form>`,
  );
}
function bookingPage() {
  const rows = S.bookings,
    text = manager() ? "Заявки студентов" : "Мои брони";
  $("#app").innerHTML = `<div class="heading pad"><h2>${text}<span class="count">${rows.length}</span></h2>
 <div class="row">${iconButton("refresh", "refresh-cw", "Обновить", "", "btn")}<a href="/api/bookings.csv" class="btn">${ico("file-down")}Скачать CSV</a></div></div>
 <div class="toolbar"><div class="tabs">${Object.entries({ all: "Все", ...status })
   .map(([k, t]) => button("tab", t, "", k, S.tab === k ? "selected" : ""))
   .join("")}</div>
 <label class="find">${ico("search")}<input type="search" aria-label="Поиск заявок" id="bookSearch" placeholder="Поиск по заявкам" value="${esc(S.search)}"></label></div>
 <div id="bookingList"></div>`;
  bookingRows();
}
function bookingRows() {
  const rows = S.bookings.filter(
    (b) =>
      (S.tab === "all" || S.tab === b.status) &&
      [b.title, b.school, b.name, b.email, b.code, b.city, b.country]
        .join(" ")
        .toLowerCase()
        .includes(S.search.trim().toLowerCase()),
  );
  $("#bookingList").innerHTML = rows.length
    ? rows
        .map(
          (b) => `<button class="booking" data-a="receipt" data-id="${b.id}">
 <img src="/photos/${b.location}.jpg" alt="">
 <span class="who"><small>${b.code}</small><strong>${esc(b.title)}</strong><small>${esc(manager() ? b.name : b.school)}</small></span>
 <span class="when"><b>${period(b)}</b><small>${pl(b.seats, "место", "места", "мест")} · ${eur(b.total)}</small></span>${badge(b.status)}${ico("chevron-right", 20)}</button>`,
        )
        .join("")
    : empty(
        S.bookings.length ? "Нет совпадений" : "Здесь появятся брони",
        S.bookings.length
          ? "Выберите другой статус или измените поиск."
          : manager()
            ? "Поделитесь каталогом со студентами или перейдите в деморежим студента."
            : "Выберите курс и дату начала в каталоге.",
        S.bookings.length ? button("resetBooks", "Сбросить") : button("catalog", "К курсам", "book-open"),
      );
}
async function receipt(id, created = false) {
  const b = await api("bookings/" + id),
    active = ["pending", "confirmed"].includes(b.status);
  const manage = manager() && b.status === "pending";
  show(
    created ? "Места зарезервированы" : "Бронь " + b.code,
    `<div class="stack receipt">
 <div class="row spread"><strong>LinguaPort · ${b.code}</strong>${badge(b.status)}</div>
 <div><h2>${esc(b.title)}</h2><p>${esc(b.school)}, ${b.city}</p></div>
 <dl>${[
   ["Студент", b.name],
   ["Почта", b.email],
   ["Период", period(b)],
   ["Уровень", b.level],
   ["Места", b.seats + " × " + eur(b.price)],
   ["За обучение", eur(b.total)],
 ]
   .map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`)
   .join("")}</dl>
 <div><h3>История заявки</h3>
 ${b.history.map((h) => `<div class="history">${ico("circle-check", 17)}<div><b>${status[h.status]}</b><small>${h.role === "student" ? "Студент" : "Менеджер"} · ${new Date(h.created).toLocaleString("ru-RU")}</small>${h.comment ? `<p class="desc">${esc(h.comment)}</p>` : ""}</div></div>`).join("")}</div>
 <small>Учебная бронь. Оплата и запись в реальную школу не производятся.</small>
 ${
   manage
     ? `<form id="decision" data-id="${b.id}" class="stack noprint"><label>Ответ студенту<textarea maxlength="500" name="comment" rows="2" placeholder="При отказе укажите причину"></textarea></label>
 <div class="row end"><button class="btn danger" value="declined">Отклонить</button>${b.start > S.today ? '<button value="confirmed" class="btn primary">Подтвердить</button>' : ""}</div></form>`
     : ""
 }
 <div class="row end noprint">${!manager() && active && b.start > S.today ? button("cancel", "Отменить бронь", "", id, "link red") : ""}${button("print", "Печать", "printer")}${created ? button("bookings", "Мои брони", "ticket", "", "btn primary") : ""}</div></div>`,
  );
}
async function action(el) {
  const k = el.dataset.a,
    key = el.dataset.id,
    id = Number(key);
  if (["catalog", "bookings", "fav", "compare"].includes(k)) return go(k);
  switch (k) {
    case "profile":
      return profile();
    case "close":
      return modal.close();
    case "demo":
      await api("demo", "POST", { role: key });
      modal.close();
      return start();
    case "logout":
      await api("logout", "POST", {});
      localStorage.lpLogout = 1;
      modal.close();
      return start();
    case "register":
      return showLogin(true);
    case "login":
      return showLogin();
    case "filters":
      return filters();
    case "reset":
      S.filter = {};
      modal.close();
      return refresh();
    case "clear":
      delete S.filter[key];
      return refresh();
    case "tab":
      S.tab = key;
      return bookingPage();
    case "resetBooks":
      S.tab = "all";
      S.search = "";
      return bookingPage();
    case "refresh":
      await refresh();
      return notice("Список обновлён");
    case "receipt":
      return receipt(id);
    case "print":
      return window.print();
    case "cancel":
      if (!confirm("Отменить бронь и вернуть места в каталог?")) return;
      await api("bookings/" + id, "PATCH", { status: "cancelled" });
      modal.close();
      await refresh();
      return notice("Бронь отменена. Места снова доступны.");
    case "course":
      return course(id);
    case "heart": {
      const on = !S.fav.includes(id);
      await api("courses/" + id + "/favorite", on ? "PUT" : "DELETE");
      await refresh();
      return notice(on ? "Курс добавлен в избранное" : "Курс удалён из избранного");
    }
    case "compareOne": {
      const on = !S.compare.includes(id);
      if (on && S.compare.length === 3) return notice("Можно сравнить до трёх курсов");
      S.compare = on ? [...S.compare, id] : S.compare.filter((x) => x !== id);
      if (S.page === "compare") await refresh();
      else {
        header();
        el.outerHTML = compareButton({ id });
      }
      return notice(on ? "Добавлено к сравнению" : "Убрано из сравнения");
    }
    case "create":
      return courseForm();
    case "edit":
      return courseForm(S.active);
    case "archiveTab":
      S.archive = !S.archive;
      return refresh();
    case "archive":
      if (!confirm(S.active.archived ? "Восстановить курс?" : "Перенести курс в архив?")) return;
      await api("courses/" + id, "PATCH", { version: S.active.version, archived: !S.active.archived });
      modal.close();
      await refresh();
      return notice("Статус курса изменён");
    case "delete":
      if (
        !confirm(
          "Удалить курс вместе с отменёнными и отклонёнными заявками? Восстановить данные будет нельзя.",
        )
      )
        return;
      await api("courses/" + id, "DELETE", { version: S.active.version, confirm: true });
      modal.close();
      await refresh();
      return notice("Курс удалён");
    case "addGroup":
      return show(
        "Добавить группу",
        `<form class="stack" id="addGroup" data-id="${id}">${groupRow({}, true)}<button class="btn primary">Сохранить</button></form>`,
      );
    case "another":
      if ($("#groups").children.length === 12) throw Error("До 12 дат при создании курса.");
      return $("#groups").insertAdjacentHTML("beforeend", groupRow());
    case "removeGroup":
      if ($("#groups").children.length <= 1) throw Error("Оставьте хотя бы одну дату.");
      return el.closest(".group").remove();
  }
}
async function submit(form, button) {
  const body = data(form),
    id = Number(form.dataset.id);
  switch (form.id) {
    case "login":
      await api(button.dataset.register === "true" ? "register" : "login", "POST", body);
      return start();
    case "searchbar":
      S.filter = { ...S.filter, ...body };
      await refresh();
      return;
    case "filters":
      S.filter = { ...S.filter, ...($("#searchbar") ? data($("#searchbar")) : {}), ...body };
      modal.close();
      return refresh();
    case "reserve": {
      const b = await api("bookings", "POST", {
        ...body,
        group_id: Number(body.group_id),
        seats: Number(body.seats),
        version: S.active.version,
      });
      await refresh();
      return receipt(b.id, true);
    }
    case "decision":
      await api("bookings/" + id, "PATCH", { ...body, status: button.value });
      await refresh();
      return receipt(id);
    case "courseForm":
      body.groups = [...form.querySelectorAll(".group")].map((r) => ({
        start: r.querySelector("[name=start]").value,
        capacity: Number(r.querySelector("[name=capacity]").value),
      }));
      delete body.start;
      delete body.capacity;
      for (const k of ["weeks", "price", "lessons"]) body[k] = Number(body[k]);
      if (id) body.version = S.active.version;
      await api(id ? "courses/" + id : "courses", id ? "PATCH" : "POST", body);
      S.archive = false;
      modal.close();
      await refresh();
      return notice("Программа сохранена");
    case "addGroup":
      await api("courses/" + id, "PATCH", {
        version: S.active.version,
        add_group: { ...body, capacity: Number(body.capacity) },
      });
      modal.close();
      await refresh();
      return notice("Новая группа добавлена");
  }
}
document.addEventListener("click", async (e) => {
  const el = e.target.closest("[data-a]");
  if (!el || el.disabled) return;
  el.disabled = true;
  try {
    await action(el);
  } catch (e) {
    error(e);
  } finally {
    el.disabled = false;
  }
});
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target,
    btn = e.submitter || form.querySelector("button:not([type=button])");
  if (form.dataset.busy) return;
  form.dataset.busy = "1";
  if (btn) btn.disabled = true;
  try {
    await submit(form, btn);
  } catch (e) {
    error(e);
  } finally {
    delete form.dataset.busy;
    if (btn) btn.disabled = false;
  }
});
document.addEventListener("change", (e) => {
  if (["group", "seats"].includes(e.target.id)) reprice();
  if (e.target.id === "sort") {
    S.filter.sort = e.target.value;
    refresh().catch(error);
  }
});
document.addEventListener("input", (e) => {
  if (e.target.id === "bookSearch") {
    S.search = e.target.value;
    bookingRows();
  }
});
start(true).catch((e) => {
  $("#app").innerHTML = empty("Не удалось открыть приложение", esc(e.message), '<a href="/">Повторить</a>');
});
