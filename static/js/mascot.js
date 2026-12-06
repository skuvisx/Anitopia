// Karakter anime chibi interaktif (Ani-chan): berjalan saat scroll, muncul pop-up berbeda di tiap bagian, dan bereaksi saat diklik.
(() => {
  const root = document.getElementById("maskot-anime");
  const balon = document.getElementById("maskot-balon");
  const teks = document.getElementById("maskot-teks");
  const tombol = document.getElementById("maskot-tombol");
  const tutup = document.getElementById("maskot-sembunyi");
  const bangun = document.getElementById("maskot-bangun");
  if (!root || !balon || !teks || !tombol) return;

  const PESAN_SEKSI = {
    intro: "Yokoso! Selamat datang di Anitopia — mau cari anime seru malam ini?",
    trending: "Geser kiri–kanan buat cek anime yang lagi trending & tayang hari ini!",
    hero: "Klik poster apa saja buat lihat detail, skor AI, dan link streaming legal!",
    era: "Naik jalur waktu anime! Kamu tim 90s, 2000s, 2010s, atau 2020s?",
    tujuan: "Capek scroll cari tontonan? Biar AI Anitopia bantu pilihin 5 terbaik!",
    dataset: "Ribuan anime MyAnimeList dianalisis & terus update tiap musim!",
    model: "Di balik layar ada TF-IDF + Cosine + MMR + Random Forest lho!",
  };

  const PESAN_HALAMAN = {
    catalog: "Filter berdasarkan genre, tahun, atau klik tab Trending hari ini!",
    predict: "Tulis anime favorit atau suasana cerita, nanti AI pilihin 5 paling cocok!",
    contact: "Kenalan sama dua kreator di balik Anitopia: txc & skuvis!",
  };

  const TIPS_KLIK = [
    "Tip: Kamu bisa isi sampai 3 anime favorit sekaligus di halaman Rekomendasi!",
    "Tip: Klik tombol tema di bar menu atas buat ganti Mode Gelap / Terang!",
    "Tip: Semua tautan tonton mengarah ke platform resmi: Netflix, Crunchyroll, Bstation, & Muse ID!",
    "Tip: Coba kata kunci mood seperti 'time travel' atau 'found family' di Rekomendasi!",
    "Ganbatte! Semoga nemu anime favorit baru malam ini!",
  ];

  let timerJalan;
  let timerBalon;
  let indeksTips = 0;
  let seksiAktif = "";

  function tampilPesan(kalimat, loncat = false) {
    if (root.classList.contains("terlipat")) return;
    teks.textContent = kalimat;
    balon.classList.remove("sembunyi", "pop");
    void balon.offsetWidth;
    balon.classList.add("pop");
    if (loncat) {
      root.classList.remove("loncat");
      void root.offsetWidth;
      root.classList.add("loncat");
      setTimeout(() => root.classList.remove("loncat"), 520);
    }
    clearTimeout(timerBalon);
    // Di layar HP, balon otomatis meredup setelah 5 detik agar tidak menghalangi bacaan
    if (window.innerWidth <= 720) {
      timerBalon = setTimeout(() => balon.classList.add("sembunyi"), 5000);
    }
  }

  // Simpan preferensi sembunyi / tampil di localStorage
  try {
    if (localStorage.getItem("anitopia_maskot") === "lipat") {
      root.classList.add("terlipat");
      if (bangun) bangun.hidden = false;
    }
  } catch {}

  tutup?.addEventListener("click", () => {
    root.classList.add("terlipat");
    if (bangun) bangun.hidden = false;
    try { localStorage.setItem("anitopia_maskot", "lipat"); } catch {}
  });

  bangun?.addEventListener("click", () => {
    root.classList.remove("terlipat");
    bangun.hidden = true;
    try { localStorage.setItem("anitopia_maskot", "buka"); } catch {}
    tampilPesan("Hai lagi! Ani-chan siap nemenin jelajah anime!", true);
  });

  // Klik maskot -> loncat senang & tampilkan tip baru
  tombol.addEventListener("click", () => {
    const tip = TIPS_KLIK[indeksTips % TIPS_KLIK.length];
    indeksTips += 1;
    tampilPesan(tip, true);
  });

  // Reaksi berjalan saat halaman di-scroll
  window.addEventListener("scroll", () => {
    if (root.classList.contains("terlipat")) return;
    root.classList.add("jalan");
    clearTimeout(timerJalan);
    timerJalan = setTimeout(() => root.classList.remove("jalan"), 220);
  }, { passive: true });

  // Reaksi saat ganti tema Dark / Light
  window.addEventListener("anitopia:tema", (e) => {
    const gelap = e.detail?.tema === "dark";
    tampilPesan(
      gelap
        ? "Mode Gelap aktif! Enak banget buat maraton anime malam-malam."
        : "Mode Terang aktif! Cerah kayak langit Tokyo pagi hari.",
      true,
    );
  });

  // Pop-up pesan berbeda-beda sesuai section yang sedang di-scroll
  const daftarSeksi = [...document.querySelectorAll("[data-seksi]")];
  if (daftarSeksi.length && "IntersectionObserver" in window) {
    const pengamat = new IntersectionObserver(
      (entri) => {
        for (const e of entri) {
          if (!e.isIntersecting) continue;
          const kode = e.target.dataset.seksi;
          if (kode && kode !== seksiAktif && PESAN_SEKSI[kode]) {
            seksiAktif = kode;
            tampilPesan(PESAN_SEKSI[kode], kode !== "intro");
          }
        }
      },
      { rootMargin: "-35% 0px -45% 0px", threshold: 0.05 },
    );
    daftarSeksi.forEach((s) => pengamat.observe(s));
  } else {
    const halaman = document.body.dataset.halaman;
    if (PESAN_HALAMAN[halaman]) tampilPesan(PESAN_HALAMAN[halaman], false);
  }
})();
