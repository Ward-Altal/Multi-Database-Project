const $ = (q) => document.querySelector(q),
  modal = $("dialog"),
  page = $("#page");
const esc = (v) =>
  String(v ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const fmt = (n) => (n == null ? "—" : Number(n).toLocaleString("en-US"));
let home,
  sites,
  guides,
  current,
  timeout,
  seq = 0;
async function api(path, data) {
  const res = await fetch(
    "/api/" + path,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : {},
  );
  const value = await res.json();
  if (!res.ok) throw Error(value.error || "Service unavailable");
  return value;
}
function notify(msg) {
  const el = $("#notice");
  el.hidden = false;
  el.textContent = msg;
  clearTimeout(timeout);
  timeout = setTimeout(() => (el.hidden = true), 4000);
}
function fail(e) {
  if (modal.open) {
    $("#error").hidden = false;
    $("#error").textContent = e.message;
    return;
  }
  notify(e.message);
}
function show(title, html) {
  $("#panel").innerHTML =
    `<h2>${title}</h2><div id="error" hidden class="error"></div>${html}`;
  if (!modal.open) modal.showModal();
}
function choices(key, values) {
  return `<fieldset><legend>${key == "languages" ? "Preferred languages" : "Interests"}</legend>${values.map((v, i) => `<label><input type="checkbox" name="${key}" value="${v}" ${i ? "" : "checked"}> ${v}</label>`).join("")}</fieldset>`;
}
function account(signup = false) {
  const me = home.me;
  if (me)
    return show(
      esc(me.name),
      `<p>${esc(me.email)}</p><p>${esc(me.interests.join(", "))}</p><p>${esc(me.languages.join(", "))}</p><button onclick="mutate('logout',{})">Sign out</button>`,
    );
  show(
    signup ? "Create an account" : "Sign in",
    `<form data-op="${signup ? "signup" : "login"}">
    ${signup ? '<label>Name<input required name="name" maxlength="60"></label>' : ""}
    <label>Email<input required name="email" type="email"></label>
    <label>Password<input required name="password" type="password" minlength="8" placeholder="8 or more characters"></label>
    ${signup ? choices("interests", ["History", "Photography", "Hiking", "Food", "Religious", "Archaeology", "Architecture"]) + choices("languages", ["Arabic", "English", "French", "German", "Spanish"]) : ""}
    <button>${signup ? "Create account" : "Sign in"}</button> <button type="button" class="text" onclick="account(${!signup})">${signup ? "Sign in instead" : "Create account"}</button>
    </form><hr><button class="secondary" onclick="mutate('demo',{})">Use demo visitor · Sara</button>`,
  );
}
async function mutate(op, data) {
  const buttons = [...document.querySelectorAll("button")];
  buttons.forEach((b) => (b.disabled = true));
  try {
    await api(op, data);
    modal.close();
    if (op == "book") {
      location.hash = "bookings";
      notify("Request saved");
      return;
    }
    await render();
    notify(
      {
        signup: "Account created",
        demo: "Signed in as Sara",
        login: "Welcome back",
        logout: "Signed out",
        review: "Review saved",
        status: "Booking " + data.status,
      }[op],
    );
  } catch (e) {
    fail(e);
  } finally {
    buttons.forEach((b) => (b.disabled = false));
  }
}
document.addEventListener("submit", (e) => {
  e.preventDefault();
  const f = e.target,
    fd = new FormData(f),
    data = Object.fromEntries(fd);
  if (f.dataset.op == "signup")
    for (const k of ["languages", "interests"]) data[k] = fd.getAll(k);
  if (data.rating) data.rating = Number(data.rating);
  mutate(f.dataset.op, data);
});
function book(kind, id) {
  if (!home.me) return account();
  const stay = kind == "house",
    item = (stay ? current.houses : current.tours).find((x) => x.id == id);
  const tomorrow = new Date(Date.parse(home.today) + 86400000)
    .toISOString()
    .slice(0, 10);
  show(
    stay ? "Request a stay" : "Request a tour",
    `<p>${esc(item.name)} · ₪${item.price} ${stay ? "per night" : "per person"}</p>
    <form data-op="book"><input type="hidden" name="kind" value="${kind}"><input type="hidden" name="item" value="${id}">
    <label>${stay ? "Check-in" : "Visit date"}<input type="date" name="start" required min="${home.today}" value="${home.today}"></label>
    ${stay ? `<label>Check-out<input type="date" name="end" min="${tomorrow}" value="${tomorrow}" required></label>` : ""}
    <button>Send request</button></form>`,
  );
}
function review(id, kind) {
  show(
    "Review the " + (kind == "house" ? "guesthouse" : kind),
    `<form data-op="review"><input type="hidden" name="id" value="${id}"><input type="hidden" name="kind" value="${kind}">
    <label>Rating<select name="rating">${[5, 4, 3, 2, 1].map((n) => `<option value="${n}">${n} / 5</option>`).join("")}</select></label>
    <label>Your experience<textarea rows="4" name="text" required maxlength="500"></textarea></label><button>Post review</button></form>`,
  );
}
function profile(p) {
  return `<details><summary class="sub">${esc(p.name)} · Provider details</summary>
    <p dir="auto">${esc(p.description)}</p><p>${esc(p.services.join(" · "))}</p>
    <div class="metadata">Photo metadata · ${esc(p.photos[0].file)} · ${esc(p.photos[0].caption)}</div></details>`;
}
function links(arr, fn) {
  return (
    arr
      .map(
        (x) =>
          `<div class="line spread"><a href="#site/${x.id}">${esc(sites[x.id].name)}</a><span class="sub">${fn(x)}</span></div>`,
      )
      .join("") || '<p class="sub">No matches in this sample.</p>'
  );
}
function options(list) {
  return list
    .map(
      (s) =>
        `<option value="${s.id}" ${s.id == current.site.id ? "selected" : ""}>${esc(s.name)} · ${s.city} · ${s.ar}</option>`,
    )
    .join("");
}
function filterSites(q) {
  const list = home.sites.filter((s) =>
    [s.name, s.city, s.ar, ...s.tags]
      .join(" ")
      .toLowerCase()
      .includes(q.trim().toLowerCase()),
  );
  $("#sites").innerHTML = list.length
    ? options(list)
    : '<option value="">No matches</option>';
  $("#sites").size = q ? Math.max(2, Math.min(5, list.length)) : 1;
  if (q) $("#sites").selectedIndex = -1;
}
function siteHTML(d) {
  current = d;
  const { site: s, network: n, metrics: m, reviews: r } = d;
  return `<div class="picker spread"><div><strong>Explore Palestine</strong> &nbsp; <small>${home.sites.length} sites</small></div>
   <input type="search" aria-label="Search sites" placeholder="Search by site, city or interest" oninput="filterSites(this.value)" onkeydown="if(event.key=='Enter'&&$('#sites').options[0]?.value)location.hash='site/'+$('#sites').options[0].value">
   <select aria-label="Choose a site" id="sites" onchange="if(this.value)location.hash='site/'+this.value">${options(home.sites)}</select></div>
   <div class="hero"><section><div class="tag">${s.city} &nbsp; / &nbsp; ${s.type}</div><h1>${esc(s.name)}</h1><div class="arabic" lang="ar">${s.ar}</div>
   <p>${esc(s.description)}</p><div class="figures"><div><b>${fmt(m.visits)}</b><span>Site visits</span></div><div><b>${fmt(m.rating)} ${m.rating ? "★" : ""}</b><span>${r.count} site reviews</span></div><div><b>${fmt(m.lead)}</b><span>Avg. lead days</span></div></div></section>
   <div class="art"><img alt="Illustration of a guide and two visitors in the Palestinian hills" src="/masar.png"></div></div>
   <details class="inspect"><summary>Behind the page &nbsp; / &nbsp; ${d.live ? "4 live databases" : "Rehearsal · simulated stores"}<span>${d.live ? "Redis" : "Cache"} ${d.cache.site} &nbsp; · &nbsp; ${d.ms} ms</span></summary>
   <p><b>MongoDB</b> &nbsp; Site ${s.id}, guesthouses and ${r.count} written site reviews. The review query runs on every request.</p>
   <p><b>Neo4j</b> &nbsp; ${n.guides.length} guides and ${n.nearby.length} nearby sites. Recommendations use shared interests.</p>
   <p><b>Cassandra</b> &nbsp; ${m.visits} visits, ${m.known} with known lead time. Ratings come from submitted reviews. ${d.live ? "Replication factor " + d.replication + " · " + d.consistency + "." : ""}</p>
   <p><b>Redis</b> &nbsp; cache:site:${s.id} ${d.cache.site} · cache:tours:${s.id} ${d.cache.tours}. This page adds one view.</p>
   <button class="secondary" onclick="reloadPage()">Repeat query</button></details>
   <div class="grid"><div><section class="block"><h2>Guided tours</h2>
   ${d.tours
     .map(
       (
         t,
       ) => `<div class="line spread"><div><h3 dir="auto">${esc(t.name)}</h3><p>${t.hours} hr · ${esc(guides[t.guide].languages.join(", "))}</p>${profile(guides[t.guide])}</div>
   <div class="price"><strong>₪${t.price}</strong> / guest<br><button onclick="book('tour','${t.id}')">Book tour</button></div></div>`,
     )
     .join("")}</section>
   <section class="block"><h2>Stay in ${s.city}</h2>${d.houses.map((h) => `<div class="line spread"><div><h3>${esc(h.name)}</h3><p>${esc(h.services.join(" · "))}</p>${profile(h)}</div><div class="price"><strong>₪${h.price}</strong> / night<br><button onclick="book('house','${h.id}')">Book stay</button></div></div>`).join("")}</section></div>
   <div><section class="block"><h2>Nearby sites</h2>${links(n.nearby, (x) => x.km + " km")}<small>Approximate straight-line distances</small></section>
   <section class="block"><h2>Top reviews</h2>${r.top.map((v) => `<div class="line"><div class="spread"><b>${esc(v.name)}</b><span class="stars">${"★".repeat(v.rating)}</span></div><p dir="auto">${esc(v.text)}</p></div>`).join("") || "<p>No written reviews yet.</p>"}</section>
   <section><h2>Visitors with similar interests</h2>${home.me ? links(n.recommended, (x) => x.peers + " visitors") : '<button class="secondary" onclick="account()">Sign in for suggestions</button>'}</section></div></div>`;
}
async function reloadPage() {
  try {
    const y = scrollY;
    page.innerHTML = siteHTML(await api("site/" + current.site.id));
    $(".inspect").open = true;
    scrollTo(0, y);
  } catch (e) {
    fail(e);
  }
}
function bookingsHTML(list) {
  return (
    `<div class="heading"><h1>My bookings</h1><p>Demo controls let you act as the provider and simulate the end of a visit.</p></div>` +
    (list.length
      ? list
          .map((b) => {
            const buttons =
              {
                requested: ["confirmed", "cancelled"],
                confirmed: ["completed", "cancelled"],
              }[b.status] || [];
            return `<article class="ticket"><div class="spread"><h3>${esc(b.label)}</h3><div class="tag">${b.status}</div></div><p>${b.start} ${b.end ? " to " + b.end : " · " + esc(guides[b.guide].name)} ${b.site ? ` · <a href="#site/${b.site}">View site ↗</a>` : ""}</p>
    <div class="row">${buttons.map((s) => `<button class="${s == "cancelled" ? "secondary" : ""}" onclick="mutate('status',{id:'${b.id}',status:'${s}'})">${{ confirmed: "Confirm", cancelled: "Cancel", completed: "Complete" }[s]}</button>`).join("")}
    ${b.status == "completed" ? (b.house ? ["house"] : ["site", "guide"]).map((k) => (b.reviews.some((r) => r.kind == k) ? "" : `<button onclick="review('${b.id}','${k}')">Review ${k == "house" ? "guesthouse" : k}</button>`)).join("") : ""}</div>
    ${b.reviews.map((r) => `<p>${r.kind} · ${r.rating}/5 · ${esc(r.text)}</p>`).join("")}</article>`;
          })
          .join("")
      : '<div class="empty"><p>No requests yet.</p><a class="button" href="#site/s02">Explore sites</a></div>')
  );
}
function bars(title, rows, label = (k) => k) {
  const max = Math.max(...rows.map((x) => x[1]), 1);
  return `<section class="block"><h2>${title}</h2>${rows.map(([k, n]) => `<div class="bar"><div class="spread"><span>${label(k)}</span><b>${fmt(n)}</b></div><i style="width:${(100 * n) / max}%"></i></div>`).join("") || "<p>No activity yet.</p>"}</section>`;
}
function analyticsHTML(d) {
  const link = (k) => `<a href="#site/${k}">${esc(sites[k].name)}</a>`;
  const scores = (x) =>
    Object.entries(x)
      .filter((e) => e[1] != null)
      .sort((a, b) => b[1] - a[1]);
  return `<div class="heading"><h1>Tourism analytics</h1><p>Sample records from ${d.months[0][0]} to ${d.months.at(-1)[0]}. Coverage after 2025 is partial. Stays do not count as site visits.</p></div>
    <div class="figures totals"><div><b>${fmt(d.visits)}</b><span>Recorded visits</span></div><div><b>${fmt(d.lead)} days</b><span>Mean lead time · ${fmt(d.known)} visits</span></div><div><b>${d.seasons[0][0]}</b><span>Highest seasonal total</span></div></div>
    <div class="grid"><div>${bars("Most visited sites", d.top.slice(0, 7), link)}${bars("Busiest dates", d.days)}${bars("Page views · " + (home.live ? "last 7 days" : "this rehearsal"), d.hot, link)}</div>
    <div>${bars("Visits by season", d.seasons)}${bars("Site ratings out of 5", scores(d.sites), link)}${bars("Guide ratings out of 5", scores(d.guides), (k) => esc(guides[k].name))}<p class="sub">Ratings include written reviews only. Unrated providers and sites are omitted.</p>
    <details><summary>Monthly totals and weekday averages</summary>${bars("Monthly visits", d.months)}${bars(
      "Visits per active day",
      d.week.map((x) => [x.weekday, x.avg_visits]),
    )}</details></div></div>`;
}
async function render() {
  const id = ++seq,
    route = location.hash.slice(1) || "site/s02";
  try {
    const h = await api("home");
    if (id !== seq) return;
    home = h;
    sites = Object.fromEntries(h.sites.map((s) => [s.id, s]));
    guides = Object.fromEntries(h.guides.map((g) => [g.id, g]));
    $("#account").innerHTML =
      `<button onclick="account()">${h.me ? esc(h.me.name.slice(0, 22)) : "Sign in"}</button>`;
    $("#mode").textContent = h.live
      ? "Connected · MongoDB, Neo4j, Cassandra and Redis"
      : "Rehearsal · in memory only";
    document
      .querySelectorAll("nav a")
      .forEach((a) =>
        a.classList.toggle(
          "active",
          a.hash.split("/")[0] == "#" + route.split("/")[0],
        ),
      );
    const html =
      route == "bookings"
        ? h.me
          ? bookingsHTML(await api("bookings"))
          : '<div class="empty"><h2>My bookings</h2><button onclick="account()">Sign in to continue</button></div>'
        : route == "analytics"
          ? analyticsHTML(await api(route))
          : siteHTML(await api(sites[route.slice(5)] ? route : "site/s02"));
    if (id === seq) page.innerHTML = html;
  } catch (e) {
    page.innerHTML = `<div class="empty">${esc(e.message)} <button onclick="render()">Retry</button></div>`;
  }
}
window.onhashchange = () => {
  modal.close();
  scrollTo(0, 0);
  render();
};
render();
