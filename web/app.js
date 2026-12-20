"use strict";
const main = document.querySelector("#main");
const nav = document.querySelector("#nav");
const account = document.querySelector("#account");
const meta = {
  vacancies: ["Вакансии", "вакансию", "работодатель", "employer"],
  resumes: ["Резюме", "резюме", "соискатель", "candidate"]
};
let user = null;
let revision = 0;
let messageTimer;

function safe(value) {
  return String(value ?? "").replace(/[&<>"']/g, char =>
    ({"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"})[char]);
}
function note(message) {
  clearTimeout(messageTimer);
  const el = document.querySelector("#toast");
  el.textContent = message;
  messageTimer = setTimeout(() => { el.textContent = ""; }, 3400);
}
async function request(path, method = "GET", data = null) {
  const options = {method, headers: {}};
  if (method !== "GET") {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(data || {});
  }
  const response = await fetch("/api/" + path, options);
  const result = await response.json();
  if (!response.ok) {
    if (response.status === 401 && user) {
      user = null;
      location.hash = "/login";
    }
    throw Error(result.error || "Запрос не выполнен.");
  }
  return result;
}
const money = x => new Intl.NumberFormat("ru-RU").format(x);
const date = x => new Date(x).toLocaleDateString("ru-RU");
const pay = (k, r) => k === "resumes" ? money(r.salary) + " ₽" :
  `${money(r.salary_min)} – ${money(r.salary_max)} ₽`;
function input(label, name, value = "", type = "text", attrs = "required") {
  return `<label>${label}<input type="${type}" name="${name}"
    value="${safe(value)}" ${attrs}></label>`;
}
function select(label, name, values, value) {
  const options = values.map(([k,v]) => `<option value="${safe(k)}"
    ${value === k ? "selected" : ""}>${safe(v)}</option>`).join("");
  return `<label>${label}<select name="${name}">${options}</select></label>`;
}
const pairs = values => values.map(v => [v, v]);
const errBox = '<p class="error" role="alert"></p>';
const link = (url, label, cls = "btn") =>
  `<a class="${cls}" href="#/${url}">${safe(label)}</a>`;
function topbar(active) {
  nav.innerHTML = user ? [["vacancies","Вакансии"],["resumes","Резюме"],
    ["applications","Отклики"]].map(([key,title]) =>
      `<a ${key === active ? 'aria-current="page"' : ""} href="#/${key}">${title}</a>`).join("") : "";
  account.innerHTML = user ? `<span>${safe(user.name)}</span>
    <button class="light" data-action="logout">Выйти</button>` : "";
}
function loginPage(register) {
  return `<section class="auth"><div class="cover"><h1>Вакансии<br>и резюме</h1>
    <strong aria-hidden="true">↗</strong></div><form data-form="auth">
    <h2>${register ? "Создать аккаунт" : "Войти в Смену"}</h2>
    ${register ? input("Имя", "name", "", "text", "required maxlength=80") +
      select("Тип аккаунта","role",[["candidate","Соискатель"],["employer","Работодатель"]]) : ""}
    ${input("Электронная почта","email","","email","required autocomplete=email")}
    ${input("Пароль","password","","password",
      "required minlength=8 maxlength=128 autocomplete=" + (register ? "new-password" : "current-password"))}
    ${register ? '<p class="small">От 8 до 128 символов</p>' : ""}${errBox}
    <div class="actions"><button>${register ? "Зарегистрироваться" : "Войти"}</button>
    ${link(register ? "login" : "register", register ? "Уже есть аккаунт" : "Регистрация","back")}
    </div></form></section>`;
}
function filterForm(kind, query) {
  const val = key => query.get(key) || "";
  const bounds = 'min=0 max=999999999 step=1';
  return `<form class="filter" data-form="filter"><h2>Параметры</h2>
    ${input("Ключевые слова","q",val("q"),"search",'maxlength=160 placeholder="Должность, навык"')}
    <div class="two">${input("Доход от, ₽","min",val("min"),"number",bounds)}
    ${input("До, ₽","max",val("max"),"number",bounds)}</div>
    ${kind === "vacancies" ? select("Формат работы","mode",
      [["","Любой формат"],...pairs(["Офис","Гибрид","Удалённо"])],val("mode")) : ""}
    ${select("Сортировка","sort",[["new","Сначала новые"],["asc","По возрастанию дохода"],
      ["desc","По убыванию дохода"]],val("sort"))}
    ${user.role === meta[kind][3] ? `<label class="check"><input type="checkbox" name="mine"
      value="1" ${val("mine") ? "checked" : ""}>Только мои</label>` : ""}
    ${errBox}<div class="actions"><button>Найти</button>${link(kind,"Сбросить","back")}</div></form>`;
}
function card(kind, r) {
  const vacancy = kind === "vacancies";
  return `<a class="card" href="#/${kind}/${r.id}"><div class="row">
    <h3>${safe(r.title)}</h3><span class="money">${pay(kind,r)}</span></div>
    <p>${safe(vacancy ? r.company : r.author)}</p><div class="chips">
    <span class="chip">${safe(vacancy ? r.work_mode : r.skills)}</span>
    <span class="small">${date(r.created_at)}</span></div></a>`;
}
async function catalogPage(kind, q) {
  const items = await request(kind + "?" + q);
  const vacancy = kind === "vacancies";
  const cta = user.role === meta[kind][3] ? link(kind + "/new",
    vacancy ? "Создать вакансию" : "Создать резюме") : "";
  return `<section class="hero"><div><h1>${vacancy ? "Каталог вакансий" : "База резюме"}</h1>
    <p>${vacancy ? "Должности, компании и условия работы" : "Специалисты, навыки и ожидания по доходу"}</p></div>
    ${cta}</section><div class="grid">${filterForm(kind,q)}<section>
    <p class="results">Найдено записей: ${items.length}</p>
    ${items.map(r => card(kind,r)).join("") || '<div class="card empty">По этим условиям ничего не найдено.</div>'}
    </section></div>`;
}
function formPage(kind, r = {}) {
  const v = kind === "vacancies";
  const title = (r.id ? "Редактировать " : "Создать ") + meta[kind][1];
  const bounds = "required min=0 max=999999999 step=1";
  return `<div class="readable">${link(kind + (r.id ? "/" + r.id : ""), "← Назад","back")}
    <h1>${title}</h1><form class="panel" data-form="record">
    ${input(v ? "Название вакансии" : "Желаемая должность","title",r.title,"text","required maxlength=120")}
    ${v ? '<div class="two">' + input("Компания","company",r.company,"text","required maxlength=100") +
      select("Формат работы","work_mode",pairs(["Гибрид","Офис","Удалённо"]),r.work_mode) + "</div>" :
      input("Ключевые навыки","skills",r.skills,"text","required maxlength=350")}
    ${v ? '<div class="two">' + input("Зарплата от, ₽","salary_min",r.salary_min,"number",bounds) +
      input("Зарплата до, ₽","salary_max",r.salary_max,"number",bounds) + "</div>" :
      input("Желаемая зарплата, ₽","salary",r.salary,"number",bounds)}
    <label>${v ? "Описание и требования" : "Опыт и образование"}
    <textarea name="description" minlength="10" maxlength="4000" required>${safe(r.description)}</textarea></label>
    ${errBox}<div class="actions"><button>${r.id ? "Сохранить изменения" : "Опубликовать"}</button>
    ${link(kind + (r.id ? "/" + r.id : ""), "Отмена","btn light")}</div></form></div>`;
}
async function detailPage(kind, id) {
  const r = await request(kind + "/" + id);
  const vacancy = kind === "vacancies";
  let action = "";
  if (r.owner_id === user.id) {
    action = `<div class="actions">${link(kind + "/" + id + "/edit","Редактировать")}
      <button class="danger" data-action="delete">Удалить</button></div>`;
  } else if (vacancy && user.role === "candidate") {
    const own = await request("resumes?mine=1");
    action = own.length ? `<form data-form="apply" class="panel"><h2>Отклик на вакансию</h2>
      ${select("Ваше резюме","resume_id",own.map(x => [String(x.id),x.title]))}
      ${errBox}<button>Отправить отклик</button></form>` :
      `<div class="panel"><p>Для отклика нужно резюме.</p><div class="actions">
      ${link("resumes/new","Создать резюме")}</div></div>`;
  }
  return `<div class="readable">${link(kind,"← " + meta[kind][0],"back")}
    <section class="hero"><div><h1>${safe(r.title)}</h1>
    <p>${safe(vacancy ? r.company : r.author)} · ${pay(kind,r)} в месяц</p></div></section>
    <article class="panel"><div class="chips"><span class="chip">${safe(vacancy ? r.work_mode : r.skills)}</span>
    <span class="small">${date(r.created_at)} · ${safe(r.author)}</span></div>
    <h2 style="margin-top:16px">${vacancy ? "Описание вакансии" : "Опыт и образование"}</h2>
    <p class="prose">${safe(r.description)}</p>${r.owner_id === user.id ? action : ""}</article>
    ${r.owner_id !== user.id ? action : ""}</div>`;
}
async function inboxPage() {
  const items = await request("applications");
  return `<section class="hero"><div><h1>Отклики</h1><p>${user.role === "employer" ?
    "Кандидаты на ваши вакансии" : "Ваши заявки и решения работодателей"}</p></div></section>
    <div class="panel"><p class="results">Всего откликов: ${items.length}</p>` +
    (items.map(a => `<article class="card"><div class="row"><h3>
      ${link("vacancies/" + a.vacancy_id,a.vacancy,"back")}</h3>
      <span class="chip">${safe(a.status)}</span></div>
      <p>${safe(a.company)} · ${safe(a.candidate)} · ${date(a.created_at)}</p>
      ${link("resumes/" + a.resume_id,a.resume,"back")}
      ${user.role === "employer" ? `<form data-form="status" data-id="${a.id}">
        ${select("Решение","status",pairs(["На рассмотрении","Приглашение","Отказ"]),a.status)}
        ${errBox}<button>Обновить статус</button></form>` : ""}</article>`).join("") ||
      "<p>Откликов пока нет.</p>") + "</div>";
}
function route() {
  const [path, search] = location.hash.slice(1).split("?");
  return {parts:(path || "/vacancies").split("/").filter(Boolean),
    query:new URLSearchParams(search)};
}
async function render() {
  const run = ++revision;
  const {parts,query} = route();
  const [kind,id,edit] = parts;
  topbar(kind);
  try {
    let html;
    if (!user) html = loginPage(kind === "register");
    else if (kind === "applications") html = await inboxPage();
    else if (meta[kind]) {
      if (!id) html = await catalogPage(kind,query);
      else if (id === "new") html = user.role === meta[kind][3] ? formPage(kind) : "<p>Недостаточно прав.</p>";
      else if (edit === "edit") {
        const r = await request(kind + "/" + id);
        html = r.owner_id === user.id ? formPage(kind,r) : "<p>Недостаточно прав.</p>";
      } else html = await detailPage(kind,id);
    } else { location.hash = "/vacancies"; return; }
    if (run === revision) { main.innerHTML = html; window.scrollTo(0,0); }
  } catch (e) {
    if (run === revision) main.innerHTML = `<p class="error">${safe(e.message)}</p>
      ${link("vacancies","К каталогу","back")}`;
  }
}
document.addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.target;
  const type = form.dataset.form;
  const [kind,id] = route().parts;
  const data = Object.fromEntries(new FormData(form));
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    if (type === "auth") {
      user = await request(kind === "register" ? "register" : "login","POST",data);
      location.hash = "/vacancies";
      await render();
    } else if (type === "filter") {
      if (data.min && data.max && Number(data.min) > Number(data.max))
        throw Error("Зарплата от превышает верхнюю границу.");
      const q = new URLSearchParams(Object.entries(data).filter(([,v]) => v !== ""));
      location.hash = "/" + kind + "?" + q;
    } else if (type === "record") {
      const fresh = id === "new";
      const r = await request(fresh ? kind : kind + "/" + id, fresh ? "POST" : "PUT",data);
      location.hash = "/" + kind + "/" + r.id;
      note("Запись сохранена");
    } else if (type === "apply") {
      await request("applications","POST",{...data,vacancy_id:id});
      location.hash = "/applications";
      note("Отклик отправлен");
    } else if (type === "status") {
      await request("applications/" + form.dataset.id,"PATCH",data);
      await render();
      note("Статус обновлён");
    }
  } catch (e) { form.querySelector(".error").textContent = e.message; }
  finally { button.disabled = false; }
});
document.addEventListener("click", async event => {
  const action = event.target.closest("[data-action]")?.dataset.action;
  if (!action) return;
  try {
    if (action === "logout") {
      await request("logout","POST");
      user = null;
      location.hash = "/login";
      await render();
    } else if (action === "delete" && confirm("Удалить запись и связанные с ней отклики?")) {
      const [kind,id] = route().parts;
      await request(kind + "/" + id,"DELETE");
      location.hash = "/" + kind;
      note("Запись удалена");
    }
  } catch (e) { note(e.message); }
});
window.addEventListener("hashchange",render);
(async () => {
  try { user = await request("me"); } catch (e) { user = null; }
  await render();
})();
