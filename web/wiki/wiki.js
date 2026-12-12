// Sidebar for every wiki page. Edit PAGES to add a page.
// The open page lists its own sections, read from its <h2> headings.
const PAGES = [
  ["", "Overview"],
  ["terms", "Terms and keys"],
  ["data", "Data and scope"],
  ["tenders", "Tenders and work orders"],
  ["budget-promises", "Budget promises"],
  ["roads", "Roads and the map"],
  ["parks-lakes", "Parks and lakes"],
  ["drains-streetlights-water", "Drains, streetlights and water"],
  ["documents", "Documents"],
  ["architecture", "Data architecture"],
  ["build", "Product options"]
];
const here = location.pathname.replace(/\/$/, "").replace(/\.html$/, "").split("/").pop();
const slug = here === "wiki" || here === "index" ? "" : here;
const nav = document.querySelector("nav.toc");
const secs = [...document.querySelectorAll("main section[id]")];
const sub = secs.map(s => `<li><a href="#${s.id}">${s.querySelector("h2").textContent}</a></li>`).join("");
nav.innerHTML = "<ol>" + PAGES.map(([s, t]) =>
  `<li class="page${s === slug ? " here" : ""}"><a href="/wiki${s ? "/" + s : ""}">${t}</a>` +
  (s === slug ? `<ol class="sub">${sub}</ol>` : "") + "</li>").join("") +
  '<li class="sep" aria-hidden="true"></li><li class="page"><a href="/wiki/review">Extraction review →</a></li></ol>';

// Highlight the section in view.
const links = [...nav.querySelectorAll("ol.sub a")];
const byId = Object.fromEntries(links.map(a => [a.hash.slice(1), a]));
const io = new IntersectionObserver(es => {
  es.forEach(e => { if (e.isIntersecting) { links.forEach(a => a.classList.remove("on")); byId[e.target.id]?.classList.add("on"); } });
}, { rootMargin: "-20% 0px -70% 0px" });
secs.forEach(s => io.observe(s));
