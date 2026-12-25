// Hasta Geçmişi: sonuç listesi ve hasta sayfası çizimi.
// Bilgisayar (hastagecmisi/web) ve telefon (docs) sayfaları AYNI dosyayı kullanır; docs/render.js bunun kopyasıdır
// (tests/test_core.py ikisinin aynı olduğunu denetler). Veri içermez.

export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];
const AYK = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"];
export function day(d, short) {
  if (!d) return "";
  const m = /^(\d{4})-(\d{2})(?:-(\d{2}))?/.exec(d);
  if (!m) return d;
  const a = (short ? AYK : AY)[+m[2] - 1];
  return m[3] ? `${+m[3]} ${a} ${m[1]}` : `${a} ${m[1]}`;
}
// Yedek: sadeleştirilmiş addan baş harf büyütme (Türkçe ı/i tahmini yapılmaz)
const title = (s) => (s ? String(s).split(" ").map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ") : "");
const na = '<span class="na" title="Kayıtta yok">—</span>';
const v = (x) => (x == null || x === "" ? na : esc(x));
const KIND = { freeze: "Dondurma", thaw: "Çözme", use: "Kullanım", discard: "Atma", transfer_out: "Devir" };
const fileName = (p) => String(p || "").split(/[\\/]/).pop();

export function resultsHtml(results, q) {
  if (!results.length)
    return `<div class="none">“${esc(q)}” için kayıt bulunamadı. Adın yalnızca bir kısmını ya da dosya numarasını deneyin.</div>`;
  return results.map((x) => `<button class="res" role="option" data-k="${esc(x.key)}">
     <span class="n">${esc(x.female_name || title(x.female) || "Adı kayıtta yok")}</span>
     <span class="p">${x.male_name || x.male ? "eşi " + esc(x.male_name || title(x.male)) : "eş bilgisi yok"}</span>
     <span class="m">${x.records} kayıt${x.first ? `, ${day(x.first, 1)}${x.last && x.last !== x.first ? " – " + day(x.last, 1) : ""}` : ""}${
       x.match_dates && x.match_dates.length ? `<br>Eşleşen tarih: <mark>${x.match_dates.map((d) => esc(day(d, 1))).join("</mark>, <mark>")}</mark>` : ""}</span>
   </button>`).join("");
}

function stockHtml(d) {
  const rem = Math.max(d.remaining, 0), total = Math.max(d.frozen, rem);   // çözülen ve kullanılan aynı örneği sayabilir
  let viz = "";
  if (total > 0 && total <= 80) {
    viz = `<div class="straws anim" aria-hidden="true">${Array.from({ length: total }, (_, i) =>
      `<i class="${i < rem ? "" : "used"}" style="animation-delay:${Math.min(i * 18, 600)}ms"></i>`).join("")}</div>
         <div class="legend">Dolu çubuk: kalan. Boş çubuk: çözülen, kullanılan, atılan veya devredilen.</div>`;
  } else if (total > 80) {
    viz = `<div class="ratio" aria-hidden="true"><i style="width:${(100 * rem) / total}%"></i></div><div class="legend">Dondurulanların %${Math.round((100 * rem) / total)}'i kalmış.</div>`;
  }
  return `<div class="panel stock">
    <div class="big"><b class="${rem ? "" : "zero"}">${rem}</b><span>${esc(d.type_tr)} kaldı</span></div>${viz}
    <dl class="ledger"><dt>Dondurulan</dt><dd>${d.frozen}</dd><dt>Çözülen</dt><dd>${d.thaw}</dd><dt>Kullanılan</dt><dd>${d.use}</dd>
      ${d.discard ? `<dt>Atılan</dt><dd>${d.discard}</dd>` : ""}${d.transfer_out ? `<dt>Devredilen</dt><dd>${d.transfer_out}</dd>` : ""}</dl>
    ${d.verify && !d.warnings.length ? '<div class="warn">Bu sayı doğrulanmalı: kayıtlar birbiriyle tam uyuşmuyor.</div>' : ""}
    ${d.warnings.map((w) => `<div class="warn">${esc(w)}</div>`).join("")}
    <details><summary>Hangi kayıtlardan hesaplandı (${d.sources.length})</summary><table>${d.sources.map((s) =>
      `<tr><td>${esc(day(s.date, 1))}</td><td>${esc(KIND[s.kind] || s.kind)}</td><td class="num">${s.count ?? "?"}</td><td>${esc(fileName(s.file))}</td></tr>`).join("")}</table></details>
  </div>`;
}

function detailHtml(c, tr) {
  const f = (label, val, cls = "") => (val == null || val === "" ? "" : `<div class="${cls}"><span class="lbl">${label}</span>${esc(val)}</div>`);
  const out = [f("Uyarı / protokol", c.protocol), f("MII", c.mii), f("Döllenme", c.fertilized), f("Embriyo kalitesi", c.embryo_quality),
    f("Transfer", [c.transfer_date && day(c.transfer_date), tr, c.transfer_quality].filter(Boolean).join(", ")),
    f("Notlar", c.notes, "wide"), f("Gizli notlar", c.notes_conf, "wide")].join("");
  return (out || '<div class="wide lblmut">Bu tedavi için tablodakilerden başka bilgi kayıtlı değil.</div>') +
    (c.conflict ? '<div class="wide warn">Bu tedavinin kopyaları farklı dosyalarda farklı değerlerle geçiyor; en son dosyadaki gösteriliyor.</div>' : "");
}

function cyclesHtml(cs) {
  if (!cs.length) return '<div class="panel empty">Bu hasta için tedavi kaydı yok.</div>';
  let y = null, rows = "";
  cs.forEach((c, i) => {
    const d = c.cycle_date || c.month, yy = (d || "").slice(0, 4);
    if (yy !== y) { y = yy; rows += `<tr class="yr"><td colspan="8">${esc(yy || "Tarihsiz")}</td></tr>`; }
    const tr = [c.transfer_day, c.transfer_count != null ? c.transfer_count + " embriyo" : null].filter(Boolean).join(", ");
    const fet = /fet|donuk|frozen|çözdürme|cozdurme/i.test(c.treatment_type || "");
    const src = c.source || { file: c.file, ref: c.src_ref };
    rows += `<tr class="c" data-i="${i}"><td class="date"><button class="open" aria-expanded="false" aria-controls="d${i}">${esc(day(d, 1))}</button>${
        c.notes_hint ? '<span class="note-dot" title="Notlarında dondurma/embriyo geçiyor"></span>' : ""}</td>
      <td>${c.treatment_type ? `<span class="type${fet ? " fet" : ""}">${esc(c.treatment_type)}</span>` : na}</td>
      <td class="num">${v(c.oocytes)}</td><td class="num opt">${v(c.mii)}</td><td class="num opt">${v(c.fertilized)}</td><td class="num">${v(c.embryos)}</td>
      <td class="opt">${tr ? esc(tr) : na}</td><td class="out">${v(c.outcome)}</td></tr>
      <tr class="d" id="d${i}" hidden><td colspan="8"><div class="detail">${detailHtml(c, tr)}
        <div class="src">Kaynak: ${esc(fileName(src.file))}, ${esc(src.ref)}</div>
      </div></td></tr>`;
  });
  return `<div class="panel tl-wrap"><table class="tl"><thead><tr><th>Tarih</th><th>Tedavi</th><th class="num">Oosit</th><th class="num opt">MII</th><th class="num opt">Döllenme</th><th class="num">Embriyo</th><th class="opt">Transfer</th><th>Sonuç</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

export function patientHtml(p) {
  const inv = Object.values(p.inventory);
  const months = p.cycles.map((c) => c.cycle_date || c.month).filter(Boolean).sort();
  const nos = [...new Set(p.cycles.map((c) => c.protocol_no).filter(Boolean))];
  const births = [...new Set(p.cycles.map((c) => c.birth_date).filter(Boolean))];
  const facts = [`<b>${p.cycles.length} tedavi</b>` + (months.length ? `, ${day(months[0])}${months.length > 1 ? " ile " + day(months.at(-1)) + " arasında" : ""}` : "")];
  if (nos.length) facts.push(`dosya no ${nos.map(esc).join(", ")}`);
  if (births.length) facts.push(`doğum tarihi ${births.map((b) => esc(day(b))).join(", ")}`);
  const verifyLines = p.inventory_lines.filter((l) => l.startsWith("Doğrulanmalı:"));   // tür bazlı uyarılar kartın içinde
  return `<button class="back" data-act="back">‹ Sonuçlar</button>
    <div class="who"><h1>${esc(p.female_name || "Adı kayıtta yok")}</h1>${p.male_name ? `<span class="spouse">eşi ${esc(p.male_name)}</span>` : ""}</div>
    <p class="facts">${facts.join("; ")}.</p>
    ${p.similar.length ? `<div class="panel similar"><p>Aşağıdaki kayıtlar aynı kişiye ait olabilir. Aynı hastaysa birleştirin; tedaviler ve örnekler birlikte gösterilir.</p>
      ${p.similar.map((s) => `<div class="row"><b>${esc(s.female_name || title(s.female))}, eşi ${esc(s.male_name || title(s.male))}</b>
        <button class="btn primary" data-a="${esc(p.key)}" data-b="${esc(s.key)}" data-v="merge">Aynı hasta, birleştir</button>
        <button class="btn" data-a="${esc(p.key)}" data-b="${esc(s.key)}" data-v="separate">Farklı kişi</button></div>`).join("")}</div>` : ""}
    <div class="cols">
      <section><h2>Tedaviler</h2>${cyclesHtml(p.cycles)}</section>
      <section class="inv"><h2>Dondurulmuş örnekler</h2>
        ${inv.length ? inv.map(stockHtml).join("") : '<div class="panel empty">Bu hasta için dondurma kaydı yok.</div>'}
        ${verifyLines.map((l) => `<div class="warn">${esc(l)}</div>`).join("")}
        <div class="tank">${esc(p.note)}</div>
      </section>
    </div>`;
}

// Hasta sayfasındaki tıklamaları bağlar. onDecide(a, b, verdict) bir Promise döndürür; sonra sayfa yeniden çizilir.
export function wirePatient(root, { onBack, onDecide }) {
  root.querySelectorAll("tr.c").forEach((r) => (r.onclick = () => {
    const b = r.querySelector(".open"), d = root.querySelector("#d" + r.dataset.i), on = b.getAttribute("aria-expanded") !== "true";
    b.setAttribute("aria-expanded", on); d.hidden = !on;
  }));
  root.querySelectorAll(".similar .btn").forEach((b) => (b.onclick = () => onDecide(b.dataset.a, b.dataset.b, b.dataset.v)));
  const back = root.querySelector('[data-act="back"]');
  if (back) back.onclick = onBack;
}

// Arama kutusu: yazarken arar, ok tuşlarıyla gezinir, Enter ile açar. search(q) bir Promise<sonuçlar> döndürür.
export function wireSearch(input, list, { search, open }) {
  let t, results = [], cur = -1, openKey = null;
  const mark = (scroll) => list.querySelectorAll(".res").forEach((b, i) => {
    b.setAttribute("aria-current", String(b.dataset.k === openKey || i === cur));
    if (i === cur && scroll) b.scrollIntoView({ block: "nearest" });
  });
  async function find() {
    const q = input.value.trim();
    if (!q) { results = []; list.innerHTML = ""; return; }
    results = await search(q); cur = -1;
    list.innerHTML = resultsHtml(results, q);
    list.querySelectorAll(".res").forEach((b) => (b.onclick = () => go(b.dataset.k)));
    mark();
  }
  const go = (k) => { openKey = k; mark(); open(k); };
  input.addEventListener("input", () => { clearTimeout(t); t = setTimeout(find, 180); });
  input.addEventListener("keydown", (e) => {
    if (!results.length) return;
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); cur = (cur + (e.key === "ArrowDown" ? 1 : -1) + results.length) % results.length; mark(true); }
    else if (e.key === "Enter") { e.preventDefault(); go(results[Math.max(cur, 0)].key); }
  });
  return { refresh: find };
}
