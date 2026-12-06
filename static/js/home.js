// Home: carousel trending live ala streaming + tombol geser kiri-kanan, hero 3D parallax, stasiun era, dan Chart.js responsif tema.
const { esc, desimal, titik, poster, kerangka, amati } = window.Anitopia;
const hemat = !document.documentElement.classList.contains("gerak");

// ---------------------------------------------------------------- hero ikut bergerak 3D saat digulir
const hero = document.querySelector(".hero");
if (hero && !hemat) {
  let antre = false;
  const hitungGulirHero = () => {
    const r = hero.getBoundingClientRect();
    const p = Math.min(Math.max((window.innerHeight - r.top) / (window.innerHeight + r.height), 0), 1);
    // Fokus efek parallax saat hero melintasi layar (0 -> 1)
    hero.style.setProperty("--gulir", Math.max(0, (p - 0.35) / 0.65).toFixed(3));
    antre = false;
  };
  addEventListener("scroll", () => {
    if (antre) return;
    antre = true;
    requestAnimationFrame(hitungGulirHero);
  }, { passive: true });
  hitungGulirHero();
}

// ---------------------------------------------------------------- carousel trending hari ini (gaya platform streaming)
function kartuTren(a, indeks) {
  const tautanCepat = (a.tonton || []).slice(0, 3)
    .map(([nama, url]) => `<a href="${esc(url)}" target="_blank" rel="noopener" title="Cari di ${esc(nama)}">${esc(nama)}</a>`)
    .join("");
  return `
    <article class="kartu-tren">
      <button class="kartu-tren__pemicu" type="button" data-id="${a.id}">
        <span class="poster">
          <span class="kartu-tren__peringkat${indeks < 3 ? " kartu-tren__peringkat--atas" : ""}">#${indeks + 1}</span>
          ${a.skor ? `<span class="kartu-tren__skor">★ ${desimal(a.skor)}</span>` : ""}
          ${a.poster ? `<img src="${esc(a.poster)}" alt="" width="225" height="320" loading="${indeks < 5 ? "eager" : "lazy"}" onerror="this.remove()">` : ""}
        </span>
        <span class="kartu__judul">${esc(a.judul_en || a.judul)}</span>
        <span class="kartu__meta">${titik(a.era)}<span>${a.tahun ?? "Ongoing"}</span><span>${esc(a.tipe ?? "")}</span></span>
      </button>
      ${tautanCepat ? `<div class="kartu-tren__tonton" aria-label="Tautan streaming legal">${tautanCepat}</div>` : ""}
    </article>`;
}

const wadahTren = document.getElementById("trending");
document.getElementById("tren-kiri")?.addEventListener("click", () => {
  wadahTren?.scrollBy({ left: -Math.min(wadahTren.clientWidth * 0.8, 660), behavior: "smooth" });
});
document.getElementById("tren-kanan")?.addEventListener("click", () => {
  wadahTren?.scrollBy({ left: Math.min(wadahTren.clientWidth * 0.8, 660), behavior: "smooth" });
});

(async () => {
  const sumber = document.getElementById("sumber-trending");
  if (!wadahTren) return;
  wadahTren.innerHTML = kerangka(8);
  try {
    const r = await fetch("/api/trending");
    const { sumber: asal, musim, data } = await r.json();
    wadahTren.innerHTML = data.map((a, i) => kartuTren(a, i)).join("");
    amati(wadahTren);
    sumber.dataset.sumber = asal;
    sumber.textContent = asal === "live"
      ? `Live ${musim ? `· ${musim} ` : ""}via Jikan API (auto-update tiap 30 menit)`
      : "Mode cadangan: menampilkan anime terbaru terpopuler di katalog";
  } catch {
    wadahTren.innerHTML = `<p class="rel__kosong">Trending tidak bisa dimuat. Muat ulang halaman untuk mencoba lagi.</p>`;
    if (sumber) sumber.textContent = "Gagal memuat";
  }
  wadahTren.removeAttribute("aria-busy");
})();

// ---------------------------------------------------------------- papan stasiun era
const papan = document.getElementById("papan");
const stasiun = [...document.querySelectorAll(".stasiun")];
const isi = (kunci, teks) => (papan.querySelector(`[data-papan="${kunci}"]`).textContent = teks);
let aktif = 0;

function pindah(i) {
  if (i === aktif || i < 0) return;
  aktif = i;
  const s = stasiun[i].dataset;
  papan.classList.add("ganti");
  setTimeout(() => {
    papan.dataset.era = s.era;
    isi("garis", s.nama);
    isi("urut", `${i + 1} / ${stasiun.length}`);
    isi("jp", `${s.era.slice(0, 4)}年代`);
    isi("nama", s.era);
    isi("jumlah", `${s.jumlah} anime`);
    isi("sebelum", i ? `← ${stasiun[i - 1].dataset.era}` : "Awal jalur");
    isi("sesudah", i < stasiun.length - 1 ? `${stasiun[i + 1].dataset.era} →` : "Akhir jalur");
    papan.classList.remove("ganti");
  }, hemat ? 0 : 160);
}

const pengamat = new IntersectionObserver(
  (entri) => entri.forEach((e) => e.isIntersecting && pindah(stasiun.indexOf(e.target))),
  { rootMargin: "-40% 0px -59% 0px" },
);
stasiun.forEach((s) => pengamat.observe(s));

// ---------------------------------------------------------------- grafik anime per tahun (auto-update saat ganti tema!)
const kanvas = document.getElementById("grafik-tahun");
let grafikTahun = null;

addEventListener("load", () => {
  if (!kanvas || !window.Chart) return;
  if (hemat) return buatGrafik();
  const tunggu = new IntersectionObserver((e) => {
    if (e[0].isIntersecting) {
      tunggu.disconnect();
      buatGrafik();
    }
  }, { threshold: 0.25 });
  tunggu.observe(kanvas);
});

function buatGrafik() {
  const data = JSON.parse(document.getElementById("data-tahun").textContent);
  const gaya = getComputedStyle(document.documentElement);
  const warna = (v) => gaya.getPropertyValue(v).trim();
  const tahun = Object.keys(data).map(Number);
  const warnaEra = (t) => warna(t < 2000 ? "--e1990" : t < 2010 ? "--e2000" : t < 2020 ? "--e2010" : "--e2020");

  Chart.defaults.font.family = warna("--huruf");
  Chart.defaults.color = warna("--tinta-3");
  grafikTahun = new Chart(kanvas, {
    type: "bar",
    data: {
      labels: tahun,
      datasets: [{ data: Object.values(data), backgroundColor: tahun.map(warnaEra), borderRadius: 3, maxBarThickness: 18 }],
    },
    options: {
      maintainAspectRatio: false,
      animation: hemat ? false : {
        duration: 700,
        easing: "easeOutCubic",
        delay: (c) => (c.type === "data" && c.mode === "default" ? c.dataIndex * 20 : 0),
      },
      plugins: {
        legend: { display: false },
        tooltip: { callbacks: { title: (i) => `Tahun ${i[0].label}`, label: (i) => `${i.parsed.y} anime` } },
      },
      scales: {
        x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkipPadding: 12, font: { size: 12 }, color: warna("--tinta-3") } },
        y: { beginAtZero: true, border: { display: false }, grid: { color: warna("--garis") }, ticks: { font: { size: 12 }, color: warna("--tinta-3") } },
      },
    },
  });
}

window.addEventListener("anitopia:tema", () => {
  if (!grafikTahun) return;
  const gaya = getComputedStyle(document.documentElement);
  const warna = (v) => gaya.getPropertyValue(v).trim();
  grafikTahun.options.scales.x.ticks.color = warna("--tinta-3");
  grafikTahun.options.scales.y.ticks.color = warna("--tinta-3");
  grafikTahun.options.scales.y.grid.color = warna("--garis");
  grafikTahun.update("none");
});
