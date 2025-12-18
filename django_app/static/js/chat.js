(function () {
  const chat = document.getElementById("chat");
  const input = document.getElementById("chatInput");
  const sendBtn = document.getElementById("chatSend");
  const resetBtn = document.getElementById("chatReset");
  const resultsBox = document.getElementById("chatResults");
  if (!chat || !input || !sendBtn) return;

  const API_BASE = (window.API_BASE || "").replace(/\/+$/, "");


  function addMsg(text, who) {
    const div = document.createElement("div");
    div.className = "msg " + who;
    div.textContent = text;
    chat.appendChild(div);
    chat.scrollTop = chat.scrollHeight;
  return div;
  }

  async function postJSON(url, bodyObj) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(bodyObj),
    credentials: "same-origin",
  });

  const raw = await res.text();

  // Robust JSON parsing (handles NaN/Infinity or accidental prefixes)
  const tryParse = (s) => {
    try { return JSON.parse(s); } catch (e) { return null; }
  };

  let data = tryParse(raw);

  if (!data) {
    // Replace invalid JSON tokens that commonly appear from Python/NumPy
    const cleaned = raw
      .replace(/\bNaN\b/g, "null")
      .replace(/\bInfinity\b/g, "null")
      .replace(/\b-Infinity\b/g, "null");
    data = tryParse(cleaned);
  }

  if (!data) {
    // Extract the first {...} block if the server returned extra text
    const start = raw.indexOf("{");
    const end = raw.lastIndexOf("}");
    if (start !== -1 && end !== -1 && end > start) {
      const slice = raw.slice(start, end + 1);
      data = tryParse(slice);
    }
  }

  if (!data) {
    throw new Error(
      `Non-JSON response from ${url} (status ${res.status}). Body starts: ${raw.slice(0, 120)}`
    );
  }

  return data;
}

  async function send() {
    const msg = (input.value || "").trim();
    if (!msg) return;
    sendBtn.disabled = true;
    input.disabled = true;
    input.value = "";
    addMsg(msg, "user");

    const isAr = /[\u0600-\u06FF]/.test(msg);
    const typingEl = addMsg(isAr ? "..." : "...", "bot typing");

    try {
      // Try both URLs (slash/no-slash)
      let data;
      try {
        data = await postJSON(`${API_BASE}/api/chat`, { message: msg });
      } catch (e1) {
        data = await postJSON(`${API_BASE}/api/chat/`, { message: msg });
      }

      if (typingEl && typingEl.remove) typingEl.remove();

      if (data.reply) addMsg(data.reply, "bot");

      if (data.error) {
        addMsg((data.lang === "ar" || isAr) ? ("خطأ بالسيرفر: " + data.error) : ("Server error: " + data.error), "bot");
      }

      if (resultsBox) {
        resultsBox.innerHTML = "";
        if (Array.isArray(data.results) && data.results.length) {
          data.results.forEach((r) => {
            const card = document.createElement("div");
            card.className = "mini";
            const price = r.price_display || "";
            const label =
              data.lang === "ar"
                ? `${r.brand_name} ${r.model} — ${r.final_score_pct}% (السعر: ${price})`
                : `${r.brand_name} ${r.model} — ${r.final_score_pct}% (Price: ${price})`;

            
// thumbnail
const img = document.createElement("img");
img.className = "thumb";
img.alt = `${r.brand_name || ""} ${r.model || ""}`.trim();
img.src = r.img_url || "/static/img/phone_placeholder.png";
            img.loading = "lazy";
            img.referrerPolicy = "no-referrer";
            img.onerror = () => { img.onerror = null; img.src = "/static/img/phone_placeholder.png"; };
card.appendChild(img);

const t = document.createElement("div");
t.className = "mini-title";
t.textContent = label;
card.appendChild(t);

            card.addEventListener("click", () => {
              if (window.__PHONE3D__) {
                if (window.__PHONE3D__.setLabel) {
                  window.__PHONE3D__.setLabel(`${r.brand_name} ${r.model} — ${r.final_score_pct}%`);
                }
                const imgSrc = r.img_url || r.imgURL || r.image_url || "";
                if (imgSrc && window.__PHONE3D__.setImage) {
                  window.__PHONE3D__.setImage(imgSrc);
                }
              }
            });

            resultsBox.appendChild(card);
          });
        }
      }
      if (typingEl && typingEl.remove) typingEl.remove();
      sendBtn.disabled = false;
      input.disabled = false;

    } catch (e) {
      console.error(e);
      if (typingEl && typingEl.remove) typingEl.remove();
      sendBtn.disabled = false;
      input.disabled = false;
      addMsg((e && e.message) ? e.message : (isAr ? "تعذر الاتصال بالسيرفر." : "Error contacting server."), "bot");
    }
  }

  sendBtn.addEventListener("click", send);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") send();
  });


// Reset button: clear UI + session prefs
if (resetBtn) {
  resetBtn.addEventListener("click", async function () {
    try {
      // Try both URLs (slash/no-slash)
      try {
        await postJSON(`${API_BASE}/api/reset`, {});
      } catch (e1) {
        await postJSON(`${API_BASE}/api/reset/`, {});
      }
    } catch (e) {
      // ignore
    }

    // clear chat + results
    chat.innerHTML = "";
    if (resultsBox) resultsBox.innerHTML = "";
    input.value = "";

    // clear preference form inputs
    const form = document.querySelector("form.form");
    if (form) {
      form.querySelectorAll("input").forEach((el) => {
        if (el.type === "checkbox") el.checked = false;
        else el.value = "";
      });
    }

    // reset 3D view
    if (window.__PHONE3D__) {
      if (window.__PHONE3D__.setLabel) window.__PHONE3D__.setLabel("Click any result card to update the 3D label.");
      if (window.__PHONE3D__.setImage) window.__PHONE3D__.setImage("/static/img/phone_placeholder.png");
    }
  });
}

})();
