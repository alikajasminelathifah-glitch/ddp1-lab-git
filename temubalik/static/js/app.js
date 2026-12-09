/* Interaksi progresif & animasi halus TemuBalik UI (vanilla JS, tanpa library eksternal). */
(function () {
  "use strict";

  var prefersReducedMotion =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  document.documentElement.classList.add("js-enhanced");

  /* 1. Anti double-submit aman dengan tombol Back */
  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!(form instanceof HTMLFormElement)) return;
    if (form.getAttribute("data-no-lock") === "true") return;

    form
      .querySelectorAll('button[type="submit"], input[type="submit"]')
      .forEach(function (btn) {
        if (btn.getAttribute("data-loading") === "true") {
          event.preventDefault();
          return;
        }
        btn.setAttribute("data-loading", "true");
        btn.disabled = true;
        if (btn.tagName === "BUTTON") {
          btn.setAttribute("data-original-label", btn.textContent || "");
          btn.textContent = btn.getAttribute("data-loading-text") || "Memproses...";
        }
      });
  });

  window.addEventListener("pageshow", function () {
    document.querySelectorAll('[data-loading="true"]').forEach(function (btn) {
      btn.removeAttribute("data-loading");
      btn.disabled = false;
      var orig = btn.getAttribute("data-original-label");
      if (orig && btn.tagName === "BUTTON") btn.textContent = orig;
    });
  });

  document.addEventListener("DOMContentLoaded", function () {
    initScrollProgress();
    initStickyHeader();
    initMobileNav();
    initQuickSearchModal();
    initHeroTilt();
    initHeroSimulator();
    initCampusNodeMap();
    initBentoSpotlight();
    initScrollReveal();
    initCopyQrToken();
    initCharCounters();
    initMatchScoreMeters();
    initStatCountUp();
    initDismissibleAlerts();
    initScrollTopButton();
  });

  /* 2. Reading progress bar di puncak layar */
  function initScrollProgress() {
    var bar = document.getElementById("scroll-progress");
    if (!bar) return;
    function update() {
      var h = document.documentElement;
      var max = h.scrollHeight - h.clientHeight;
      var pct = max > 0 ? Math.min(100, (window.scrollY / max) * 100) : 0;
      bar.style.width = pct.toFixed(1) + "%";
    }
    update();
    window.addEventListener("scroll", update, { passive: true });
  }

  /* 3. Sticky glass header shadow */
  function initStickyHeader() {
    var header = document.querySelector(".site-header");
    if (!header) return;
    function sync() {
      header.classList.toggle("is-scrolled", window.scrollY > 10);
    }
    sync();
    window.addEventListener("scroll", sync, { passive: true });
  }

  /* 4. Mobile drawer */
  function initMobileNav() {
    var toggle = document.getElementById("nav-toggle");
    var nav = document.getElementById("primary-nav");
    if (!toggle || !nav) return;

    function setOpen(open) {
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      nav.classList.toggle("is-open", open);
    }

    toggle.addEventListener("click", function () {
      setOpen(toggle.getAttribute("aria-expanded") !== "true");
    });

    window.addEventListener("resize", function () {
      if (window.innerWidth >= 928) setOpen(false);
    });
  }

  /* 5. Quick Command Search Modal ("/" atau Ctrl+K) */
  function initQuickSearchModal() {
    var openBtn = document.getElementById("quick-search-open");
    var backdrop = document.getElementById("quick-search-modal");
    var input = document.getElementById("quick-search-input");
    var closeBtn = document.getElementById("quick-search-close");
    if (!openBtn || !backdrop || !input) return;

    function openModal() {
      backdrop.hidden = false;
      window.setTimeout(function () {
        input.focus();
      }, 20);
    }

    function closeModal() {
      backdrop.hidden = true;
    }

    openBtn.addEventListener("click", openModal);
    if (closeBtn) closeBtn.addEventListener("click", closeModal);
    backdrop.addEventListener("click", function (e) {
      if (e.target === backdrop) closeModal();
    });

    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && !backdrop.hidden) {
        closeModal();
        return;
      }
      var tag = (document.activeElement && document.activeElement.tagName) || "";
      var typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT";
      if ((e.key === "/" || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k")) && !typing) {
        e.preventDefault();
        openModal();
      }
    });
  }

  /* 6. Halus 3D Perspective Tilt pada kartu Hero Showcase */
  function initHeroTilt() {
    if (prefersReducedMotion) return;
    var card = document.getElementById("hero-tilt-card");
    if (!card) return;

    card.addEventListener("pointermove", function (e) {
      if (e.pointerType !== "mouse") return;
      var rect = card.getBoundingClientRect();
      var px = (e.clientX - rect.left) / rect.width - 0.5;
      var py = (e.clientY - rect.top) / rect.height - 0.5;
      var rotY = (px * 7).toFixed(2);
      var rotX = (-py * 6).toFixed(2);
      card.style.transform =
        "rotateX(" + rotX + "deg) rotateY(" + rotY + "deg)";
    });

    card.addEventListener("pointerleave", function () {
      card.style.transform = "rotateX(0deg) rotateY(0deg)";
    });
  }

  /* 7. Hero Interactive 3-Tab Live Simulator + Live Presets + Countdown */
  function initHeroSimulator() {
    var tabs = Array.prototype.slice.call(document.querySelectorAll(".sim-tab"));
    var panels = Array.prototype.slice.call(document.querySelectorAll(".sim-panel"));
    if (!tabs.length || !panels.length) return;

    function selectTab(idx) {
      tabs.forEach(function (t, i) {
        var active = i === idx;
        t.classList.toggle("is-active", active);
        t.setAttribute("aria-selected", active ? "true" : "false");
      });
      panels.forEach(function (p, i) {
        p.hidden = i !== idx;
      });
    }

    tabs.forEach(function (t, idx) {
      t.addEventListener("click", function () {
        selectTab(idx);
      });
    });

    /* Interactive Match Presets di Tab 1 */
    var PRESETS = {
      dompet: {
        title: "Dompet Kulit Hitam Eiger",
        route: "Fasilkom ↔ Perpustakaan UI · 2 jam lalu",
        score: "92",
        bars: [96, 100, 85, 80, 90],
        vals: ["43.2", "20.0", "12.8", "12.0", "4.5"]
      },
      airpods: {
        title: "AirPods Pro Gen 2 (Case Putih)",
        route: "Balairung ↔ Rektorat · 45 menit lalu",
        score: "88",
        bars: [91, 100, 85, 78, 100],
        vals: ["41.0", "20.0", "12.8", "11.7", "5.0"]
      },
      kunci: {
        title: "Kunci Motor Honda + Gantungan Biru",
        route: "Stasiun UI ↔ Masjid UI · Hari ini",
        score: "84",
        bars: [86, 100, 80, 74, 92],
        vals: ["38.7", "20.0", "12.0", "11.1", "4.6"]
      }
    };

    var presetBtns = Array.prototype.slice.call(document.querySelectorAll(".preset-btn"));
    var titleEl = document.getElementById("sim-match-title");
    var routeEl = document.getElementById("sim-match-route");
    var scoreEl = document.getElementById("sim-match-score");
    var fillEls = Array.prototype.slice.call(document.querySelectorAll("[data-sim-bar]"));
    var valEls = Array.prototype.slice.call(document.querySelectorAll("[data-sim-val]"));

    presetBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var key = btn.getAttribute("data-preset");
        var data = PRESETS[key];
        if (!data) return;

        presetBtns.forEach(function (b) {
          b.classList.toggle("is-active", b === btn);
        });
        if (titleEl) titleEl.textContent = data.title;
        if (routeEl) routeEl.textContent = data.route;
        if (scoreEl) scoreEl.textContent = data.score;
        fillEls.forEach(function (bar, i) {
          bar.style.width = (data.bars[i] || 50) + "%";
        });
        valEls.forEach(function (v, i) {
          v.textContent = data.vals[i] || "0";
        });
      });
    });

    /* Blind Verification Toggle di Tab 2 */
    var blindBtn = document.getElementById("sim-blind-toggle");
    var blindOut = document.getElementById("sim-blind-result");
    if (blindBtn && blindOut) {
      var revealed = false;
      blindBtn.addEventListener("click", function () {
        revealed = !revealed;
        blindBtn.textContent = revealed
          ? "Kunci kembali tampilan publik"
          : "Uji perbandingan ciri penemu";
        blindOut.innerHTML = revealed
          ? '<strong style="color:#86efac;">Terverifikasi cocok ✓</strong> — Jawaban Andi ("stiker biru kecil di lipatan dalam") sesuai catatan privat Budi. Status klaim: <strong>APPROVED</strong>.'
          : 'Tampilan publik: <span class="secret-mask">🔒 TERKUNCI · HANYA PENEMU</span>';
      });
    }

    /* Live Ticking QR Demo Countdown di Tab 3 */
    var cdEl = document.getElementById("sim-qr-countdown");
    if (cdEl) {
      var secs = 179;
      window.setInterval(function () {
        secs = secs > 1 ? secs - 1 : 179;
        var m = String(Math.floor(secs / 60)).padStart(2, "0");
        var s = String(secs % 60).padStart(2, "0");
        cdEl.textContent = "TTL " + m + ":" + s;
      }, 1000);
    }

    /* Dual Confirmation Interactive Pills */
    var pillOwner = document.getElementById("sim-pill-owner");
    var pillFinder = document.getElementById("sim-pill-finder");
    var qrStatus = document.getElementById("sim-qr-status");
    if (pillOwner && pillFinder && qrStatus) {
      function syncDual() {
        var o = pillOwner.classList.contains("is-confirmed");
        var f = pillFinder.classList.contains("is-confirmed");
        if (o && f) {
          qrStatus.textContent = "Kedua pihak terkonfirmasi → Status resmi: Sudah dikembalikan ✓";
          qrStatus.style.color = "#86efac";
        } else if (o || f) {
          qrStatus.textContent = "1 dari 2 pihak mengonfirmasi — menunggu pihak lainnya.";
          qrStatus.style.color = "#facc15";
        } else {
          qrStatus.textContent = "Klik kedua tombol di atas untuk menguji transaksi ganda.";
          qrStatus.style.color = "oklch(0.76 0.02 255)";
        }
      }
      [pillOwner, pillFinder].forEach(function (pill) {
        pill.addEventListener("click", function () {
          pill.classList.toggle("is-confirmed");
          pill.setAttribute("aria-pressed", pill.classList.contains("is-confirmed") ? "true" : "false");
          syncDual();
        });
      });
    }
  }

  /* 8. Interactive UI Depok Campus Node Map (SVG Nodes & Animated Glowing Edges) */
  function initCampusNodeMap() {
    var mapSvg = document.getElementById("ui-campus-svg");
    var nameEl = document.getElementById("map-zone-name");
    var noteEl = document.getElementById("map-zone-note");
    var tagsEl = document.getElementById("map-zone-neighbors");
    var ctaEl = document.getElementById("map-zone-cta");
    if (!mapSvg || !nameEl || !tagsEl || !ctaEl) return;

    var GRAPH = {
      "RIK": {
        neighbors: ["Fasilkom", "FMIPA"],
        note: "Rumpun Ilmu Kesehatan di sisi utara, terhubung ke Fasilkom & FMIPA."
      },
      "FMIPA": {
        neighbors: ["RIK", "FT", "Vokasi"],
        note: "Kawasan fakultas sains yang berdekatan dengan RIK, Teknik, dan Vokasi."
      },
      "Vokasi": {
        neighbors: ["FMIPA", "Kukusan Kelurahan"],
        note: "Program Pendidikan Vokasi UI dekat gerbang Kukusan Kelurahan."
      },
      "Fasilkom": {
        neighbors: ["Perpustakaan UI", "Balairung", "RIK", "FIB"],
        note: "Gedung A/B/C Fasilkom UI — laporan ikut dipindai ke 4 zona bertetangga."
      },
      "Perpustakaan UI": {
        neighbors: ["Fasilkom", "Balairung", "Rektorat", "Masjid UI", "FIB", "FISIP"],
        note: "Crystal of Knowledge & Danau Kenanga — simpul paling sentral di UI Depok."
      },
      "Balairung": {
        neighbors: ["Fasilkom", "Perpustakaan UI", "Rektorat", "Masjid UI", "FT"],
        note: "Koridor kegiatan utama mahasiswa, menghubungkan Fasilkom, Perpus, hingga FT."
      },
      "Rektorat": {
        neighbors: ["Perpustakaan UI", "Balairung", "Masjid UI", "FT"],
        note: "Kawasan Menara Rektorat & taman pusat kampus Depok."
      },
      "FT": {
        neighbors: ["Balairung", "Rektorat", "FMIPA"],
        note: "Area Fakultas Teknik menuju koridor Kukusan Teknik (Kutek)."
      },
      "Masjid UI": {
        neighbors: ["Perpustakaan UI", "Balairung", "Rektorat", "Stasiun UI"],
        note: "Masjid Ukhuwah Islamiyah dan jalur pejalan kaki menuju Stasiun UI."
      },
      "Stasiun UI": {
        neighbors: ["Masjid UI"],
        note: "Akses utama KRL mahasiswa UI yang terhubung langsung dengan Masjid UI."
      },
      "FIB": {
        neighbors: ["Fasilkom", "Perpustakaan UI", "FISIP", "FEB"],
        note: "Fakultas Ilmu Pengetahuan Budaya yang menjembatani klaster tengah & selatan."
      },
      "FISIP": {
        neighbors: ["Perpustakaan UI", "FIB", "FEB", "Stasiun Pondok Cina"],
        note: "Klaster FISIP dengan lalu lintas Bikun padat menuju Perpus & Stasiun Pocin."
      },
      "FEB": {
        neighbors: ["FIB", "FISIP", "Stasiun Pondok Cina"],
        note: "Sisi selatan kampus berdekatan dengan FISIP, FH, FPsi, dan Stasiun Pocin."
      },
      "Stasiun Pondok Cina": {
        neighbors: ["FEB", "FISIP"],
        note: "Titik komuter KRL selatan menuju FEB, FPsi, dan klaster sosial-humaniora."
      }
    };

    var nodes = Array.prototype.slice.call(mapSvg.querySelectorAll(".map-node"));
    var edges = Array.prototype.slice.call(mapSvg.querySelectorAll(".map-edge"));
    var baseUrl = ctaEl.getAttribute("data-items-url") || "/items";

    function activateZone(zone) {
      var info = GRAPH[zone];
      if (!info) return;

      nodes.forEach(function (n) {
        var z = n.getAttribute("data-node");
        n.classList.toggle("is-selected", z === zone);
        n.classList.toggle("is-neighbor", info.neighbors.indexOf(z) !== -1);
      });

      edges.forEach(function (edge) {
        var a = edge.getAttribute("data-from");
        var b = edge.getAttribute("data-to");
        var connected =
          (a === zone && info.neighbors.indexOf(b) !== -1) ||
          (b === zone && info.neighbors.indexOf(a) !== -1);
        edge.classList.toggle("is-active", connected);
      });

      nameEl.textContent = zone;
      if (noteEl) noteEl.textContent = info.note;

      tagsEl.innerHTML = "";
      info.neighbors.forEach(function (nb) {
        var span = document.createElement("span");
        span.className = "neighbor-tag";
        span.textContent = nb;
        tagsEl.appendChild(span);
      });

      ctaEl.href = baseUrl + "?location_zone=" + encodeURIComponent(zone);
      ctaEl.textContent = "Jelajahi laporan di " + zone + " →";
    }

    nodes.forEach(function (n) {
      n.addEventListener("click", function () {
        activateZone(n.getAttribute("data-node"));
      });
      n.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          activateZone(n.getAttribute("data-node"));
        }
      });
    });

    activateZone("Fasilkom");
  }

  /* 9. Cursor spotlight lembut di Bento cards */
  function initBentoSpotlight() {
    if (prefersReducedMotion) return;
    document.querySelectorAll(".bento-card").forEach(function (card) {
      card.addEventListener("pointermove", function (e) {
        var r = card.getBoundingClientRect();
        card.style.setProperty("--mx", (((e.clientX - r.left) / r.width) * 100).toFixed(1) + "%");
        card.style.setProperty("--my", (((e.clientY - r.top) / r.height) * 100).toFixed(1) + "%");
      });
    });
  }

  /* 10. Scroll reveal IntersectionObserver */
  function initScrollReveal() {
    var nodes = document.querySelectorAll("[data-reveal]");
    if (!nodes.length) return;
    if (prefersReducedMotion || typeof IntersectionObserver === "undefined") {
      nodes.forEach(function (el) {
        el.classList.add("is-revealed");
      });
      return;
    }
    var obs = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-revealed");
            obs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.1 }
    );
    nodes.forEach(function (el) {
      obs.observe(el);
    });
  }

  /* 11. Tombol Salin 1-Klik token QR */
  function initCopyQrToken() {
    var tokenEl = document.querySelector(".qr-code-fallback .token-code");
    if (!tokenEl) return;
    var parent = tokenEl.parentElement;
    if (!parent || parent.querySelector(".btn-copy-token")) return;

    var wrap = document.createElement("div");
    wrap.className = "qr-copy-row";
    parent.insertBefore(wrap, tokenEl);
    wrap.appendChild(tokenEl);

    var copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "btn btn-secondary btn-sm btn-copy-token";
    copyBtn.textContent = "Salin kode";
    copyBtn.addEventListener("click", function () {
      var text = (tokenEl.textContent || "").trim();
      if (!text) return;
      function done() {
        copyBtn.textContent = "Tersalin ✓";
        copyBtn.classList.add("is-copied");
        window.setTimeout(function () {
          copyBtn.textContent = "Salin kode";
          copyBtn.classList.remove("is-copied");
        }, 2000);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(fallback);
      } else {
        fallback();
      }
      function fallback() {
        var ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        try {
          document.execCommand("copy");
          done();
        } catch (_e) {}
        document.body.removeChild(ta);
      }
    });
    wrap.appendChild(copyBtn);
  }

  /* 12. Penghitung karakter live */
  function initCharCounters() {
    document.querySelectorAll("textarea[maxlength]").forEach(function (textarea) {
      var maxLen = parseInt(textarea.getAttribute("maxlength") || "0", 10);
      var minLen = parseInt(textarea.getAttribute("minlength") || "0", 10);
      if (!maxLen) return;

      var bar = document.createElement("div");
      bar.className = "char-counter-bar";
      bar.setAttribute("aria-live", "polite");
      var pill = document.createElement("span");
      pill.className = "char-counter-pill";
      var count = document.createElement("span");
      bar.appendChild(pill);
      bar.appendChild(count);
      textarea.insertAdjacentElement("afterend", bar);

      function update() {
        var len = textarea.value.trim().length;
        count.textContent = len + " / " + maxLen;
        pill.classList.remove("is-ok", "is-warn");
        if (minLen > 0) {
          if (len === 0) pill.textContent = "Minimal " + minLen + " karakter";
          else if (len < minLen) {
            pill.textContent = "Kurang " + (minLen - len) + " karakter";
            pill.classList.add("is-warn");
          } else {
            pill.textContent = "Memenuhi syarat ✓";
            pill.classList.add("is-ok");
          }
        } else {
          pill.textContent = len > 0 ? "Tercatat" : "Opsional";
        }
      }
      update();
      textarea.addEventListener("input", update);
    });
  }

  /* 13. Meter skor /matches */
  function initMatchScoreMeters() {
    document.querySelectorAll(".match-score-box").forEach(function (box) {
      var numEl = box.querySelector(".match-score-number");
      if (!numEl || box.querySelector(".score-meter-track")) return;
      var val = parseFloat((numEl.textContent || "").replace(/[^\d.]/g, ""));
      if (isNaN(val)) return;
      var pct = Math.max(0, Math.min(100, val));

      var track = document.createElement("div");
      track.className = "score-meter-track";
      var fill = document.createElement("div");
      fill.className = "score-meter-fill";
      track.appendChild(fill);
      box.appendChild(track);

      if (prefersReducedMotion) fill.style.width = pct + "%";
      else window.requestAnimationFrame(function () { fill.style.width = pct + "%"; });
    });
  }

  /* 14. Count-up angka statistik */
  function initStatCountUp() {
    if (prefersReducedMotion) return;
    document.querySelectorAll(".stat-value").forEach(function (el) {
      var raw = (el.textContent || "").trim();
      var m = raw.match(/^(\d+(?:\.\d+)?)(%?)$/);
      if (!m) return;
      var target = parseFloat(m[1]);
      var suffix = m[2] || "";
      var dec = m[1].indexOf(".") >= 0 ? m[1].split(".")[1].length : 0;
      if (target === 0) return;

      var start = null;
      function tick(ts) {
        if (!start) start = ts;
        var p = Math.min((ts - start) / 480, 1);
        var eased = 1 - Math.pow(1 - p, 3);
        el.textContent = (target * eased).toFixed(dec) + suffix;
        if (p < 1) window.requestAnimationFrame(tick);
        else el.textContent = raw;
      }
      window.requestAnimationFrame(tick);
    });
  }

  /* 15. Dismissible flash alerts */
  function initDismissibleAlerts() {
    document.querySelectorAll(".flash-list .alert").forEach(function (el) {
      if (el.querySelector(".alert-close")) return;
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "alert-close";
      btn.setAttribute("aria-label", "Tutup pemberitahuan");
      btn.innerHTML = "&times;";
      btn.addEventListener("click", function () {
        el.classList.add("is-dismissing");
        window.setTimeout(function () {
          el.remove();
        }, prefersReducedMotion ? 0 : 150);
      });
      el.appendChild(btn);
    });
  }

  /* 16. Scroll-to-top button */
  function initScrollTopButton() {
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "scroll-top-btn";
    btn.setAttribute("aria-label", "Kembali ke atas");
    btn.innerHTML =
      '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m18 15-6-6-6 6"/></svg>';
    btn.addEventListener("click", function () {
      window.scrollTo({ top: 0, behavior: prefersReducedMotion ? "auto" : "smooth" });
    });
    document.body.appendChild(btn);
    window.addEventListener(
      "scroll",
      function () {
        btn.classList.toggle("is-visible", window.scrollY > 360);
      },
      { passive: true }
    );
  }
})();
