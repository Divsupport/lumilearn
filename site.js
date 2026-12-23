// site.js - the parts EVERY page shares: Lumi the mascot, the top bar, the footer and small helpers.

// ---------- Lumi the Firefly (drawn with SVG, no picture file needed) ----------
const LUMI = `
<svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Lumi the firefly">
  <defs>
    <radialGradient id="g1" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#fff6c2"/><stop offset="55%" stop-color="#ffd84d"/>
      <stop offset="100%" stop-color="#ffb020"/></radialGradient>
    <radialGradient id="halo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffe680" stop-opacity=".75"/>
      <stop offset="100%" stop-color="#ffe680" stop-opacity="0"/></radialGradient>
    <linearGradient id="b1" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#7a5cf0"/><stop offset="100%" stop-color="#3d2a9e"/></linearGradient>
  </defs>
  <circle class="tail" cx="100" cy="142" r="58" fill="url(#halo)"/>
  <g class="wing" opacity=".75">
    <ellipse cx="62" cy="76" rx="34" ry="20" fill="#dfe8ff" transform="rotate(-28 62 76)"/>
    <ellipse cx="138" cy="76" rx="34" ry="20" fill="#dfe8ff" transform="rotate(28 138 76)"/>
  </g>
  <ellipse class="tail" cx="100" cy="138" rx="30" ry="34" fill="url(#g1)"/>
  <path d="M74 128 q26 10 52 0" stroke="#e59a00" stroke-width="3" fill="none" opacity=".5"/>
  <ellipse cx="100" cy="98" rx="34" ry="30" fill="url(#b1)"/>
  <circle cx="100" cy="66" r="30" fill="url(#b1)"/>
  <path d="M88 40 q-8 -22 -22 -24" stroke="#3d2a9e" stroke-width="4" fill="none" stroke-linecap="round"/>
  <path d="M112 40 q8 -22 22 -24" stroke="#3d2a9e" stroke-width="4" fill="none" stroke-linecap="round"/>
  <circle cx="65" cy="16" r="6" fill="#ffd84d"/><circle cx="135" cy="16" r="6" fill="#ffd84d"/>
  <circle cx="89" cy="64" r="10" fill="#fff"/><circle cx="111" cy="64" r="10" fill="#fff"/>
  <circle cx="91" cy="66" r="5.5" fill="#1c1a3a"/><circle cx="113" cy="66" r="5.5" fill="#1c1a3a"/>
  <circle cx="93" cy="63" r="2" fill="#fff"/><circle cx="115" cy="63" r="2" fill="#fff"/>
  <circle cx="78" cy="76" r="5" fill="#ff9ec7" opacity=".55"/><circle cx="122" cy="76" r="5" fill="#ff9ec7" opacity=".55"/>
  <path d="M92 79 q8 7 16 0" stroke="#fff" stroke-width="3" fill="none" stroke-linecap="round"/>
</svg>`;

// ---------- little helpers ----------
// make("p", "Hello") builds one piece of the page. Text is always safe text, never code.
function make(tag, text, more = {}) {
  const e = document.createElement(tag);
  if (text !== undefined && text !== null) e.textContent = text;
  Object.assign(e, more);
  return e;
}
function art(svg, className = "") {               // our own drawing (never member text)
  const box = make("span", null, { className }); box.innerHTML = svg; return box;
}
function card(icon, title, sub) {
  const c = make("section", null, { className: "card" }), h = make("h2");
  h.append(make("span", icon, { className: "icon" }), title);
  c.append(h);
  if (sub) c.append(make("p", sub, { className: "sub" }));
  return c;
}
function note(text, look) { return make("p", text, { className: "note " + look }); }
function busy(text) {
  const b = make("div", null, { className: "busy" }), dots = make("span", null, { className: "dots" });
  dots.append(make("span"), make("span"), make("span"));
  b.append(art(LUMI), make("span", text), dots);
  return b;
}
async function call(path, options) {              // talk to our front desk (web.py)
  const reply = await fetch(path, options);
  const data = await reply.json().catch(() => ({ error: "No answer. Try again." }));
  if (!reply.ok) {                               // keep the details, like "limit": "uploads"
    throw Object.assign(new Error(data.error || "Something broke. Try again."), { data });
  }
  return data;
}
const send = (path, data = {}) => call(path, { method: "POST",
  headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
async function attempt(button, place, work) {     // press once, show errors in red
  button.disabled = true; place.replaceChildren();
  try { await work(); }
  catch (error) { place.append(note(error.message, "bad")); }
  button.disabled = false;
}
function sky(container) {                         // sprinkle fireflies in a night sky
  for (let i = 0; i < 18; i++) {
    const f = make("span", null, { className: "fly" });
    f.style.left = Math.random() * 100 + "%"; f.style.top = Math.random() * 100 + "%";
    f.style.animationDelay = `${Math.random() * 6}s, ${Math.random() * 3}s`;
    container.append(f);
  }
}

// ---------- the top bar and the footer, the same on every page ----------
const PAGES = [["/", "App"], ["/pricing", "Pricing"], ["/faq", "FAQ"], ["/about", "About"],
               ["/contact", "Contact"]];

function topBar() {
  const header = document.getElementById("top");
  if (!header) return;
  header.className = "top";
  const inside = make("div", null, { className: "in" });
  const brand = make("a", null, { className: "brand", href: "/" });
  brand.append(art(LUMI), make("span", "LumiLearn"));
  const nav = make("nav", null, { className: "nav", ariaLabel: "Main" });
  for (const [href, name] of PAGES) {
    nav.append(make("a", name, { href, className: location.pathname === href ? "on" : "" }));
  }
  const menu = make("button", "☰", { className: "menu", ariaLabel: "Open the menu" });
  menu.onclick = () => nav.classList.toggle("open");
  const person = make("span", null, { id: "person" });
  inside.append(backButton(), brand, nav, menu, person);
  header.replaceChildren(inside);
}

// the "← Back" button: goes to the page you came from (or to the app if you came from outside)
function backButton() {
  const b = make("button", null, { className: "back", type: "button", ariaLabel: "Go back", title: "Go back" });
  b.append(art(`<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"
    stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>`),
    make("span", "Back", { className: "label" }));
  let cameFromUs = false;
  try { cameFromUs = !!document.referrer && new URL(document.referrer).origin === location.origin; } catch {}
  if (location.pathname === "/" && !cameFromUs && !location.search) b.classList.add("home");
  b.onclick = () => {
    if (cameFromUs && history.length > 1) history.back();
    else if (location.pathname !== "/") location.href = "/";
    else window.scrollTo({ top: 0, behavior: "smooth" });
  };
  return b;
}

// the soft see-through background behind every page: glowing colour clouds and little fireflies
function backdrop() {
  if (document.querySelector(".backdrop")) return;
  const b = make("div", null, { className: "backdrop" });
  b.setAttribute("aria-hidden", "true");
  for (const name of ["one", "two", "three", "four"]) b.append(make("div", null, { className: "cloud " + name }));
  for (let i = 0; i < 16; i++) {
    const f = make("span", null, { className: "spark" });
    f.style.left = Math.random() * 100 + "%"; f.style.top = Math.random() * 100 + "%";
    f.style.animationDelay = (Math.random() * -12).toFixed(1) + "s, " + (Math.random() * -4).toFixed(1) + "s";
    b.append(f);
  }
  b.append(art(`<svg class="waves" viewBox="0 0 1440 320" preserveAspectRatio="none">
    <path fill="rgba(91,75,214,.06)" d="M0 224 C240 160 480 288 720 240 S1200 128 1440 192 V320 H0Z"/>
    <path fill="rgba(255,184,32,.06)" d="M0 272 C300 224 540 304 840 272 S1260 208 1440 248 V320 H0Z"/></svg>`));
  document.body.prepend(b);
}

// FAQ and legal pages: fill the empty space under the side menu with a help card
function sideHelp() {
  document.querySelectorAll("aside.toc").forEach(toc => {
    if (toc.parentElement.classList.contains("side-stick")) return;
    const stick = make("div", null, { className: "side-stick" });
    toc.before(stick);
    const help = make("div", null, { className: "card help" });
    const fly = make("div", null, { className: "mascot" }); fly.innerHTML = LUMI;
    help.append(fly, make("h3", "Still have a question?"),
      make("p", "Lumi's team answers in less than 2 days.", { className: "small" }),
      make("a", "✉️ Contact us", { className: "btn gold wide", href: "/contact" }));
    const up = make("button", "↑ Back to top", { className: "linkbtn", type: "button" });
    up.onclick = () => window.scrollTo({ top: 0, behavior: "smooth" });
    stick.append(toc, help, up);
  });
}

function showUser(user) {                         // the little name tag on the right
  const person = document.getElementById("person");
  if (!person) return;
  person.replaceChildren();
  if (user) {
    const pill = make("a", null, { className: "pill", href: "/" });
    pill.append(make("span", user.email), make("span", user.plan === "pro" ? "Premium" : "Free",
      { className: "badge" + (user.plan === "pro" ? " pro" : "") }));
    person.append(pill);
  } else {
    person.append(make("a", "Log in", { className: "pill", href: "/#join" }));
  }
}

function footer() {
  const foot = document.getElementById("foot");
  if (!foot) return;
  foot.className = "foot";
  const inside = make("div", null, { className: "in" });
  const about = make("div"), brand = make("a", null, { className: "brand", href: "/" });
  brand.append(art(LUMI), make("span", "LumiLearn"));
  about.append(brand, make("p", "Turn any course into a quiz that remembers your mistakes. "
    + "Learn with Lumi, one glow at a time.", { className: "small", style: "color:#cfc9f5" }));
  const column = (title, links) => {
    const c = make("div"); c.append(make("h4", title));
    links.forEach(([href, name]) => c.append(make("a", name, { href }))); return c;
  };
  inside.append(about,
    column("Product", [["/", "Open the app"], ["/pricing", "Pricing"], ["/faq", "FAQ"]]),
    column("Company", [["/about", "About us"], ["/contact", "Contact us"]]),
    column("Legal", [["/legal#notice", "Legal notice"], ["/legal#privacy", "Privacy"],
      ["/legal#cookies", "Cookies"], ["/legal#terms", "Terms of use and sale"]]));
  const end = make("div", null, { className: "end" });
  end.append(make("span", `© ${new Date().getFullYear()} LumiLearn. All rights reserved.`),
             make("span", "Made with ✨ by Lumi · No ads · No tracking"));
  foot.replaceChildren(inside, end);
}

// ---------- password ticks: show which rules are done while you type ----------
const RULES = [[/.{8,}/, "8 characters or more"], [/[A-Z]/, "one capital letter"],
               [/[a-z]/, "small letters"], [/[0-9]/, "one number"],
               [/[^A-Za-z0-9]/, "one symbol (! ? # @ …)"]];
function passwordTicks(input) {
  const list = make("ul", null, { className: "ticks" });
  const items = RULES.map(([, text]) => make("li", text));
  list.append(...items);
  const check = () => RULES.forEach(([rule], i) => items[i].classList.toggle("ok", rule.test(input.value)));
  input.addEventListener("input", check); check();
  return list;
}
const strong = password => RULES.every(([rule]) => rule.test(password));
function secretBox(input) {                       // a password box with a 👁 button
  const box = make("div", null, { className: "secret" });
  const eye = make("button", "👁", { type: "button", className: "eye", ariaLabel: "Show the password" });
  eye.onclick = () => { input.type = input.type === "password" ? "text" : "password";
                        eye.textContent = input.type === "password" ? "👁" : "🙈"; };
  box.append(input, eye);
  return box;
}

// ---------- Go Premium: open the Stripe payment page ----------
async function goPremium(app, button, place) {
  if (!app.can_pay) {
    place.replaceChildren(note("Payments are not switched on yet. Come back soon! ⭐", "warn"));
    return;
  }
  await attempt(button, place, async () => {
    button.textContent = "Opening the safe payment page…";
    location.href = (await send("/api/pay")).url;
  });
}

// ---------- the welcome gift: a cheaper first month, for 2 hours after sign up ----------
function offerBanner(app, user) {
  if (!user || user.plan === "pro" || !user.offer_left) return null;
  const ends = Date.now() + user.offer_left * 1000;
  const box = make("section", null, { className: "offer" });
  const words = make("div", null, { className: "words" }), title = make("h3", "Premium for ");
  const [cost] = app.price.split(" per ");
  title.append(make("b", app.intro_price), make("s", cost), " your first month!");
  words.append(make("b", "🎁 Welcome gift for new members"), title,
    make("p", `Then ${app.price}. Cancel any time. This gift disappears when the timer ends.`,
      { className: "small" }));
  const timer = make("div", null, { className: "timer", ariaLabel: "Time left" });
  const parts = ["hours", "min", "sec"].map(label => {
    const d = make("div"), b = make("b", "00"); d.append(b, make("span", label)); timer.append(d); return b;
  });
  const errors = make("div", null, { style: "width:100%" });
  const go = make("button", "Claim my gift ⭐", { className: "btn" });
  go.onclick = () => goPremium(app, go, errors);
  box.append(make("span", "🎁", { className: "gift" }), words, timer, go, errors);
  const tick = () => {
    const left = Math.max(0, Math.round((ends - Date.now()) / 1000));
    [Math.floor(left / 3600), Math.floor(left % 3600 / 60), left % 60]
      .forEach((n, i) => { parts[i].textContent = String(n).padStart(2, "0"); });
    if (!left) { clearInterval(clock); box.remove(); }
  };
  const clock = setInterval(tick, 1000); tick();
  return box;
}

// ---------- 30 minutes without a click or a tap = logged out ----------
let idleClock = null, idleMinutes = 30, toast = null;
function stillHere() {
  localStorage.setItem("lumi-active", String(Date.now()));   // shared by all your tabs
  if (toast) { toast.remove(); toast = null; }
}
let lastTouch = 0;
function touched() { if (Date.now() - lastTouch > 5000) { lastTouch = Date.now(); stillHere(); } }
["pointerdown", "keydown", "touchstart", "wheel", "scroll"].forEach(ev =>
  addEventListener(ev, touched, { passive: true }));
function watchIdle(minutes) {
  idleMinutes = minutes || 30; stillHere();
  if (idleClock) return;
  idleClock = setInterval(async () => {
    const left = idleMinutes * 60000 - (Date.now() - (+localStorage.getItem("lumi-active") || Date.now()));
    if (left <= 0) {
      stopIdle();
      await fetch("/api/logout", { method: "POST" }).catch(() => {});
      location.href = "/?bye=idle";
    } else if (left <= 60000 && !toast) {
      toast = make("div", null, { className: "toast", role: "alert" });
      toast.append(make("span", "⏰", { style: "font-size:24px" }),
        make("span", "Still there? You will be logged out in 1 minute. Tap anywhere to stay."));
      document.body.append(toast);
    }
  }, 10000);
}
function stopIdle() { clearInterval(idleClock); idleClock = null; if (toast) { toast.remove(); toast = null; } }

// ---------- fill in the small parts written in the HTML ----------
// <span data-lumi></span> becomes Lumi. <span data-price></span> becomes "9.99 €" and so on.
const Site = {
  me: fetch("/api/me").then(r => r.json()).catch(() => ({ app: {}, user: null })),
  showUser, offerBanner, goPremium, watchIdle, stopIdle,
};
document.addEventListener("DOMContentLoaded", async () => {
  backdrop(); topBar(); footer(); sideHelp();
  document.querySelectorAll("[data-lumi]").forEach(e => { e.innerHTML = LUMI; });
  document.querySelectorAll(".sky:not([data-own])").forEach(sky);
  const { app, user } = await Site.me;
  showUser(user);
  if (user) watchIdle(app.idle_minutes);
  const [cost, per] = (app.price || "9.99 € per month").split(" per ");
  document.querySelectorAll("[data-price]").forEach(e => { e.textContent = cost; });
  document.querySelectorAll("[data-per]").forEach(e => { e.textContent = "per " + (per || "month"); });
  document.querySelectorAll("[data-free]").forEach(e => { e.textContent = app.free_uploads || 3; });
  document.querySelectorAll("[data-free-questions]").forEach(e => {
    e.textContent = app.free_questions || 5; });
  document.querySelectorAll("[data-max-mb]").forEach(e => { e.textContent = app.max_mb_pro || 100; });
  document.querySelectorAll("[data-max-mb-free]").forEach(e => { e.textContent = app.max_mb_free || 30; });
  document.querySelectorAll("[data-intro]").forEach(e => { e.textContent = app.intro_price || "4.99 €"; });
  document.querySelectorAll("[data-offer-hours]").forEach(e => { e.textContent = app.offer_hours || 2; });
});
