// 批踢踢 Redesign — 前端互動
(function () {
  // 手機版側邊選單
  const btn = document.getElementById("menuBtn");
  const scrim = document.getElementById("scrim");
  if (btn) btn.addEventListener("click", () => document.body.classList.toggle("nav-open"));
  if (scrim) scrim.addEventListener("click", () => document.body.classList.remove("nav-open"));

  // 通知自動關閉
  document.querySelectorAll(".toast").forEach((t) => {
    t.querySelector(".toast-x")?.addEventListener("click", () => t.remove());
    setTimeout(() => t.remove(), 5000);
  });

  // 密碼顯示 / 隱藏
  document.querySelectorAll(".pw-toggle").forEach((b) => {
    b.addEventListener("click", () => {
      const input = document.getElementById(b.dataset.target);
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      b.textContent = show ? "隱藏" : "顯示";
    });
  });

  // 複製文章連結
  document.querySelectorAll("[data-copy]").forEach((b) => {
    b.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(b.dataset.copy); b.textContent = "✓ 已複製"; }
      catch { b.textContent = "複製失敗"; }
      setTimeout(() => (b.textContent = "🔗 複製連結"), 1800);
    });
  });

  // 收藏看板：不重新整理頁面（fetch）
  const csrf = document.cookie.split("; ").find((c) => c.startsWith("csrftoken="))?.split("=")[1];
  document.querySelectorAll(".fav-btn[data-board]").forEach((b) => {
    b.addEventListener("click", async (e) => {
      e.preventDefault();
      const form = b.closest("form");
      try {
        const res = await fetch(form.action, {
          method: "POST",
          headers: { "X-CSRFToken": csrf, "X-Requested-With": "fetch" },
          credentials: "same-origin",
        });
        if (!res.ok) throw new Error();
        const data = await res.json();
        const label = b.textContent.includes("看板") ? "收藏看板" : "收藏";
        b.classList.toggle("on", data.favorited);
        b.textContent = data.favorited ? `★ 已${label}` : `☆ ${label}`;
        window.pttTrack("favorite_toggle", { target: data.board, detail: { on: data.favorited } });
      } catch {
        form.submit(); // 失敗時退回一般表單送出
      }
    });
  });

  // 下拉選單改變就送出（用 requestSubmit 才會觸發 submit 事件，行為紀錄才記得到）
  document.querySelectorAll("[data-autosubmit]").forEach((el) => {
    el.addEventListener("change", () => (el.form.requestSubmit ? el.form.requestSubmit() : el.form.submit()));
  });

  // ---------- 使用者回饋：按讚／倒讚 ----------
  const token = document.querySelector('meta[name="csrf-token"]')?.content || csrf;
  const postJSON = (url, data) => fetch(url, {
    method: "POST", credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRFToken": token },
    body: JSON.stringify({ ...window.pttTrackContext(), path: location.pathname, ...data }),
  }).then(async (res) => {
    const json = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(json.error || "送出失敗，請稍後再試");
    return json;
  });

  const voteBox = document.querySelector("[data-reaction]");
  if (voteBox) {
    const render = (d) => {
      voteBox.querySelectorAll("[data-vote]").forEach((b) => {
        const v = b.dataset.vote;
        b.classList.toggle("on", d.mine === v);
        b.setAttribute("aria-pressed", d.mine === v ? "true" : "false");
        b.querySelector("b").textContent = d[v];
      });
      const msg = voteBox.querySelector("[data-vote-msg]");
      if (msg) msg.textContent = d.mine === "up" ? "謝謝你的讚！" : d.mine === "down" ? "哪裡不好用？歡迎寫下意見 →" : "";
    };
    voteBox.querySelectorAll("[data-vote]").forEach((b) => {
      b.addEventListener("click", async () => {
        voteBox.classList.add("busy");
        try { render(await postJSON("/api/reaction/", { value: b.dataset.vote })); }
        catch (err) { alert(err.message); }
        finally { voteBox.classList.remove("busy"); }
      });
    });
  }

  // ---------- 使用者回饋：意見表單 ----------
  const dialog = document.getElementById("feedbackDialog");
  if (dialog) {
    const form = dialog.querySelector("form");
    const status = dialog.querySelector("[data-fb-status]");
    document.querySelectorAll("[data-open-feedback]").forEach((b) => b.addEventListener("click", (e) => {
      e.preventDefault();
      form.hidden = false; status.hidden = true;
      if (dialog.showModal) dialog.showModal(); else dialog.setAttribute("open", "");
      form.querySelector("textarea").focus();
    }));
    dialog.querySelectorAll("[data-close-feedback]").forEach((b) => b.addEventListener("click", () => dialog.close ? dialog.close() : dialog.removeAttribute("open")));
    dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); }); // 點背景關閉
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = form.querySelector("button[type=submit]");
      const data = Object.fromEntries(new FormData(form));
      delete data.csrfmiddlewaretoken;
      btn.disabled = true; btn.textContent = "送出中…";
      try {
        await postJSON("/api/feedback/", data);
        form.reset(); form.hidden = true; status.hidden = false;
      } catch (err) {
        alert(err.message);
      } finally {
        btn.disabled = false; btn.textContent = "送出意見";
      }
    });
  }

  // 推文字數提示與附圖檔名預覽
  const ci = document.querySelector(".comment-form input[name=content]");
  if (ci) ci.addEventListener("input", () => {
    ci.style.borderColor = ci.value.length > 90 ? "var(--boo)" : "";
  });
  const cfi = document.querySelector(".comment-file-input");
  const cfn = document.getElementById("commentFileName");
  if (cfi && cfn) cfi.addEventListener("change", () => {
    cfn.textContent = cfi.files?.[0] ? `已選擇圖片：${cfi.files[0].name}` : "";
  });

  // 發表／編輯文章：整合網址與本機檔案選擇／拖曳上傳
  document.querySelectorAll("[data-file-picker]").forEach((picker) => {
    const fileInput = picker.querySelector('input[type="file"]');
    const urlInput = picker.querySelector('input[type="url"]');
    const pathBox = picker.querySelector(".file-picker-path");
    const clearBtn = picker.querySelector(".file-picker-clear");
    const clearFlag = picker.querySelector("[data-clear-flag]");
    if (!fileInput || !pathBox) return;

    const initialName = (picker.dataset.initialFile || "").split("/").pop();
    const showFile = (label) => {
      pathBox.value = label;
      pathBox.hidden = false;
      if (urlInput) { urlInput.hidden = true; }
      if (clearBtn) clearBtn.hidden = false;
    };
    const showUrl = () => {
      pathBox.value = "";
      pathBox.hidden = true;
      if (urlInput) urlInput.hidden = false;
      if (clearBtn) clearBtn.hidden = true;
    };

    const sync = () => {
      const file = fileInput.files?.[0];
      if (file) {
        const kb = Math.max(1, Math.round(file.size / 1024));
        if (clearFlag) clearFlag.value = "";
        if (urlInput) urlInput.value = "";
        showFile(`${file.name}（${kb} KB）`);
      } else {
        showUrl();
      }
    };

    if (initialName) showFile(`目前已上傳：${initialName}`);

    pathBox.addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", sync);
    if (clearBtn) clearBtn.addEventListener("click", () => {
      fileInput.value = "";
      if (clearFlag) clearFlag.value = "1";
      showUrl();
    });

    ["dragenter", "dragover"].forEach((ev) => picker.addEventListener(ev, (e) => {
      e.preventDefault();
      picker.classList.add("is-dragover");
    }));
    ["dragleave", "drop"].forEach((ev) => picker.addEventListener(ev, (e) => {
      e.preventDefault();
      picker.classList.remove("is-dragover");
    }));
    picker.addEventListener("drop", (e) => {
      const files = e.dataTransfer?.files;
      if (!files?.length) return;
      const dt = new DataTransfer();
      dt.items.add(files[0]);
      fileInput.files = dt.files;
      sync();
    });
  });

  // 深淺模式切換與字級調整（儲存於 localStorage）
  const root = document.documentElement;
  const themeBtn = document.getElementById("themeToggle");
  const syncThemeBtn = () => {
    if (!themeBtn) return;
    const isDark = root.dataset.theme === "dark";
    themeBtn.textContent = isDark ? "☀️" : "🌙";
    themeBtn.setAttribute("aria-pressed", isDark ? "true" : "false");
    themeBtn.title = isDark ? "切換為淺色模式" : "切換為深色模式";
  };
  if (themeBtn) {
    syncThemeBtn();
    themeBtn.addEventListener("click", () => {
      const next = root.dataset.theme === "dark" ? "light" : "dark";
      root.dataset.theme = next;
      try { localStorage.setItem("ptt_theme", next); } catch {}
      syncThemeBtn();
    });
  }

  const fontBtns = document.querySelectorAll("[data-font-btn]");
  const syncFontBtns = () => {
    const current = root.dataset.font || "md";
    fontBtns.forEach((b) => {
      const active = b.dataset.fontBtn === current;
      b.classList.toggle("active", active);
      b.setAttribute("aria-pressed", active ? "true" : "false");
    });
  };
  if (fontBtns.length) {
    syncFontBtns();
    fontBtns.forEach((b) => b.addEventListener("click", () => {
      const size = b.dataset.fontBtn;
      root.dataset.font = size;
      try { localStorage.setItem("ptt_font_size", size); } catch {}
      syncFontBtns();
    }));
  }
})();
