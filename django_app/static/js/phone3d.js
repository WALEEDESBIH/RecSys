(function () {
  const cube = document.getElementById("phoneCube");
  const img = document.getElementById("phone3dImg");
  const backImg = document.getElementById("phone3dBackImg");
  const labelEl = document.getElementById("phone3dLabel");
  const scene = document.getElementById("phone3dScene");
  if (!cube || !scene) return;

  let rx = -8;
  let ry = 0;
  let dragging = false;
  let lastX = 0;
  let lastY = 0;

  function apply() {
    cube.style.setProperty("--rx", rx + "deg");
    cube.style.setProperty("--ry", ry + "deg");
  }
  apply();

  function onDown(e) {
    dragging = true;
    scene.classList.add("dragging");
    const p = e.touches ? e.touches[0] : e;
    lastX = p.clientX;
    lastY = p.clientY;
  }

  function onMove(e) {
    if (!dragging) return;
    const p = e.touches ? e.touches[0] : e;
    const dx = p.clientX - lastX;
    const dy = p.clientY - lastY;
    lastX = p.clientX;
    lastY = p.clientY;

    ry += dx * 0.4;
    rx -= dy * 0.3;

    // Clamp X rotation to avoid flipping too much
    rx = Math.max(-70, Math.min(70, rx));
    ry = Math.max(-45, Math.min(45, ry));
    apply();
    e.preventDefault();
  }

  function onUp() {
    dragging = false;
    scene.classList.remove("dragging");
  }

  scene.addEventListener("mousedown", onDown);
  window.addEventListener("mousemove", onMove, { passive: false });
  window.addEventListener("mouseup", onUp);

  scene.addEventListener("touchstart", onDown, { passive: true });
  window.addEventListener("touchmove", onMove, { passive: false });
  window.addEventListener("touchend", onUp);

  // Idle auto-spin (very subtle) when not dragging
  let lastT = performance.now();
  function tick(t){
    const dt = Math.min(50, t - lastT);
    lastT = t;
    if (!dragging){
      ry += dt * 0.004; // ~0.2deg per 50ms
      apply();
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);

// Expose API
  window.__PHONE3D__ = window.__PHONE3D__ || {};
  window.__PHONE3D__.setLabel = function (text) {
    if (labelEl) labelEl.textContent = text || "";
  };
  window.__PHONE3D__.setImage = function (src) {
    if (!src) return;
    if (img) img.src = src;
    if (backImg) backImg.src = src;
  };
})();
