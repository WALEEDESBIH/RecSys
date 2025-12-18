(function () {
  const canvas = document.getElementById("phone3d");
  if (!canvas) return;

  // --- 2D Fallback (always available) ---
  function drawFallback(label) {
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const w = canvas.width, h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    ctx.fillStyle = "#0b1220";
    ctx.fillRect(0, 0, w, h);

    // phone card
    const px = w * 0.33, py = h * 0.12, pw = w * 0.34, ph = h * 0.76;
    const r = 24;

    ctx.fillStyle = "#101b33";
    roundRect(ctx, px, py, pw, ph, r);
    ctx.fill();

    ctx.fillStyle = "#0e2a5a";
    roundRect(ctx, px + 16, py + 22, pw - 32, ph - 44, 18);
    ctx.fill();

    ctx.fillStyle = "rgba(255,255,255,0.92)";
    ctx.font = "15px Arial";
    ctx.fillText("3D Preview (fallback)", 14, 22);

    ctx.fillStyle = "rgba(255,255,255,0.80)";
    ctx.font = "13px Arial";
    wrapText(ctx, label || "Click a result to update this label", 14, h - 22, w - 28, 18);
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function wrapText(ctx, text, x, y, maxWidth, lineHeight) {
    const words = String(text || "").split(" ");
    let line = "";
    let yy = y;
    for (let n = 0; n < words.length; n++) {
      const testLine = line + words[n] + " ";
      const metrics = ctx.measureText(testLine);
      if (metrics.width > maxWidth && n > 0) {
        ctx.fillText(line, x, yy);
        line = words[n] + " ";
        yy += lineHeight;
      } else {
        line = testLine;
      }
    }
    ctx.fillText(line, x, yy);
  }

  // --- WebGL ---
  const gl = canvas.getContext("webgl", { antialias: true }) || canvas.getContext("experimental-webgl");
  let labelText = "Click any result card to update the 3D label.";

  if (!gl) {
    drawFallback("WebGL not supported.");
    window.__PHONE3D__ = { setLabel: (t) => drawFallback(t) };
    return;
  }

  // Shaders
  const VSH = `
    attribute vec3 aPos;
    attribute vec3 aCol;
    attribute vec2 aUV;
    uniform mat4 uMVP;
    varying vec3 vCol;
    varying vec2 vUV;
    void main() {
      vCol = aCol;
      vUV = aUV;
      gl_Position = uMVP * vec4(aPos, 1.0);
    }
  `;
  const FSH = `
    precision mediump float;
    varying vec3 vCol;
    varying vec2 vUV;
    uniform sampler2D uTex;
    uniform float uUseTex;
    void main() {
      vec4 tex = texture2D(uTex, vUV);
      vec3 col = mix(vCol, tex.rgb, clamp(uUseTex, 0.0, 1.0));
      float a = mix(1.0, tex.a, clamp(uUseTex, 0.0, 1.0));
      gl_FragColor = vec4(col, a);
    }
  `;

  function compile(type, src) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
      console.error(gl.getShaderInfoLog(s));
      return null;
    }
    return s;
  }

  const vs = compile(gl.VERTEX_SHADER, VSH);
  const fs = compile(gl.FRAGMENT_SHADER, FSH);
  if (!vs || !fs) {
    drawFallback("WebGL shader compile failed.");
    window.__PHONE3D__ = { setLabel: (t) => drawFallback(t) };
    return;
  }

  const prog = gl.createProgram();
  gl.attachShader(prog, vs);
  gl.attachShader(prog, fs);
  gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
    console.error(gl.getProgramInfoLog(prog));
    drawFallback("WebGL program link failed.");
    window.__PHONE3D__ = { setLabel: (t) => drawFallback(t) };
    return;
  }

  gl.useProgram(prog);

  // Cuboid (thin phone)
  const W = 0.35, H = 0.75, D = 0.06;
  const verts = [
    -0.35, -0.75, 0.06, 0.06, 0.17, 0.4, 0, 0,
    0.35, -0.75, 0.06, 0.06, 0.17, 0.4, 1, 0,
    0.35, 0.75, 0.06, 0.06, 0.17, 0.4, 1, 1,
    -0.35, -0.75, 0.06, 0.06, 0.17, 0.4, 0, 0,
    0.35, 0.75, 0.06, 0.06, 0.17, 0.4, 1, 1,
    -0.35, 0.75, 0.06, 0.06, 0.17, 0.4, 0, 1,
    -0.35, -0.75, -0.06, 0.05, 0.1, 0.22, 0, 0,
    -0.35, 0.75, -0.06, 0.05, 0.1, 0.22, 0, 1,
    0.35, 0.75, -0.06, 0.05, 0.1, 0.22, 1, 1,
    -0.35, -0.75, -0.06, 0.05, 0.1, 0.22, 0, 0,
    0.35, 0.75, -0.06, 0.05, 0.1, 0.22, 1, 1,
    0.35, -0.75, -0.06, 0.05, 0.1, 0.22, 1, 0,
    -0.35, -0.75, -0.06, 0.08, 0.14, 0.3, 0, 0,
    -0.35, -0.75, 0.06, 0.08, 0.14, 0.3, 1, 0,
    -0.35, 0.75, 0.06, 0.08, 0.14, 0.3, 1, 1,
    -0.35, -0.75, -0.06, 0.08, 0.14, 0.3, 0, 0,
    -0.35, 0.75, 0.06, 0.08, 0.14, 0.3, 1, 1,
    -0.35, 0.75, -0.06, 0.08, 0.14, 0.3, 0, 1,
    0.35, -0.75, -0.06, 0.08, 0.14, 0.3, 0, 0,
    0.35, 0.75, -0.06, 0.08, 0.14, 0.3, 0, 1,
    0.35, 0.75, 0.06, 0.08, 0.14, 0.3, 1, 1,
    0.35, -0.75, -0.06, 0.08, 0.14, 0.3, 0, 0,
    0.35, 0.75, 0.06, 0.08, 0.14, 0.3, 1, 1,
    0.35, -0.75, 0.06, 0.08, 0.14, 0.3, 1, 0,
    -0.35, 0.75, -0.06, 0.07, 0.12, 0.26, 0, 0,
    -0.35, 0.75, 0.06, 0.07, 0.12, 0.26, 0, 1,
    0.35, 0.75, 0.06, 0.07, 0.12, 0.26, 1, 1,
    -0.35, 0.75, -0.06, 0.07, 0.12, 0.26, 0, 0,
    0.35, 0.75, 0.06, 0.07, 0.12, 0.26, 1, 1,
    0.35, 0.75, -0.06, 0.07, 0.12, 0.26, 1, 0,
    -0.35, -0.75, -0.06, 0.07, 0.12, 0.26, 0, 0,
    0.35, -0.75, -0.06, 0.07, 0.12, 0.26, 1, 0,
    0.35, -0.75, 0.06, 0.07, 0.12, 0.26, 1, 1,
    -0.35, -0.75, -0.06, 0.07, 0.12, 0.26, 0, 0,
    0.35, -0.75, 0.06, 0.07, 0.12, 0.26, 1, 1,
    -0.35, -0.75, 0.06, 0.07, 0.12, 0.26, 0, 1,
  ];

  const buf = gl.createBuffer();
  gl.bindBuffer(gl.ARRAY_BUFFER, buf);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(verts), gl.STATIC_DRAW);

  
const stride = 8 * 4;
const aPos = gl.getAttribLocation(prog, "aPos");
const aCol = gl.getAttribLocation(prog, "aCol");
const aUV = gl.getAttribLocation(prog, "aUV");
gl.enableVertexAttribArray(aPos);
gl.vertexAttribPointer(aPos, 3, gl.FLOAT, false, stride, 0);
gl.enableVertexAttribArray(aCol);
gl.vertexAttribPointer(aCol, 3, gl.FLOAT, false, stride, 3 * 4);
gl.enableVertexAttribArray(aUV);
gl.vertexAttribPointer(aUV, 2, gl.FLOAT, false, stride, 6 * 4);

  const uMVP = gl.getUniformLocation(prog, "uMVP");
  const uTex = gl.getUniformLocation(prog, "uTex");
  const uUseTex = gl.getUniformLocation(prog, "uUseTex");

  // Texture (starts as placeholder)
  const texture = gl.createTexture();
  let hasTexture = 0.0;
  gl.bindTexture(gl.TEXTURE_2D, texture);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([120, 160, 255, 255]));
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);

  function loadTexture(url) {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = function () {
      gl.bindTexture(gl.TEXTURE_2D, texture);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
      hasTexture = 1.0;
    };
    img.onerror = function () {
      // keep placeholder
      hasTexture = hasTexture || 0.0;
    };
    img.src = url;
  }

  // Load default placeholder
  loadTexture("/static/img/phone_placeholder.png");

  // --- Column-major matrices (WebGL expects column-major) ---
  function mat4mul(a, b) {
    const out = new Float32Array(16);
    for (let c = 0; c < 4; c++) {
      for (let r = 0; r < 4; r++) {
        out[c * 4 + r] =
          a[0 * 4 + r] * b[c * 4 + 0] +
          a[1 * 4 + r] * b[c * 4 + 1] +
          a[2 * 4 + r] * b[c * 4 + 2] +
          a[3 * 4 + r] * b[c * 4 + 3];
      }
    }
    return out;
  }

  function perspective(fov, aspect, near, far) {
    const f = 1.0 / Math.tan(fov / 2);
    const nf = 1.0 / (near - far);
    return new Float32Array([
      f / aspect, 0, 0, 0,
      0, f, 0, 0,
      0, 0, (far + near) * nf, -1,
      0, 0, (2 * far * near) * nf, 0
    ]);
  }

  function translate(tx, ty, tz) {
    return new Float32Array([
      1,0,0,0,
      0,1,0,0,
      0,0,1,0,
      tx,ty,tz,1
    ]);
  }

  function rotateY(a) {
    const c = Math.cos(a), s = Math.sin(a);
    return new Float32Array([
      c,0,-s,0,
      0,1,0,0,
      s,0,c,0,
      0,0,0,1
    ]);
  }

  function rotateX(a) {
    const c = Math.cos(a), s = Math.sin(a);
    return new Float32Array([
      1,0,0,0,
      0,c,s,0,
      0,-s,c,0,
      0,0,0,1
    ]);
  }

  // Text overlay (2D) on top of WebGL
  const overlay = document.createElement("canvas");
  overlay.width = canvas.width;
  overlay.height = canvas.height;
  overlay.style.position = "absolute";
  overlay.style.pointerEvents = "none";

  const parent = canvas.parentElement;
  if (parent && getComputedStyle(parent).position === "static") parent.style.position = "relative";
  if (parent) {
    parent.appendChild(overlay);
  }
  const octx = overlay.getContext("2d");

  function drawOverlay() {
    if (!octx) return;
    octx.clearRect(0, 0, overlay.width, overlay.height);
    octx.fillStyle = "rgba(255,255,255,0.92)";
    octx.font = "14px Arial";
    octx.fillText("3D Phone Preview", 14, 22);

    octx.fillStyle = "rgba(255,255,255,0.78)";
    octx.font = "13px Arial";
    octx.fillText(labelText, 14, overlay.height - 14);
  }

  function clear() {
    gl.viewport(0, 0, canvas.width, canvas.height);
    gl.clearColor(0.04, 0.07, 0.13, 1.0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
  }

  window.__PHONE3D__ = {
    setLabel: (t) => { labelText = String(t || ""); },
    setImage: (url) => { loadTexture((url && String(url).trim()) || "/static/img/phone_placeholder.png"); },
  };

  function loop(t) {
    clear();

    const aspect = canvas.width / canvas.height;
    const P = perspective(Math.PI / 3, aspect, 0.1, 10.0);
    const T = translate(0, 0, -2.8);
    const R = mat4mul(rotateY(t * 0.001), rotateX(0.40));
    const MVP = mat4mul(P, mat4mul(T, R));

    gl.uniformMatrix4fv(uMVP, false, MVP);
    gl.drawArrays(gl.TRIANGLES, 0, 36);

    drawOverlay();
    requestAnimationFrame(loop);
  }

  requestAnimationFrame(loop);
})();
