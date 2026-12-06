// 3D Scroll Three.js yang ringan & efisien (InstancedMesh 1 draw-call, auto-pause saat tab tersembunyi).
// Menampilkan kelopak sakura 3D + cincin kristal anime yang bergerak halus mengikuti guliran & kursor.
(() => {
  const kanvas = document.getElementById("kanvas-3d");
  if (!kanvas || !window.THREE || matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const THREE = window.THREE;
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({
      canvas: kanvas,
      alpha: true,
      antialias: window.innerWidth >= 768,
      powerPreference: "high-performance",
    });
  } catch {
    return; // WebGL tidak tersedia: situs tetap jalan mulus tanpa 3D
  }

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(48, window.innerWidth / window.innerHeight, 0.1, 100);
  camera.position.set(0, 0, 16);

  const isMobile = () => window.innerWidth < 768;
  const setUkuran = () => {
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isMobile() ? 1.25 : 1.6));
    renderer.setSize(window.innerWidth, window.innerHeight, false);
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.updateProjectionMatrix();
  };
  setUkuran();

  // Pencahayaan lembut
  const ambient = new THREE.AmbientLight(0xffffff, 0.9);
  const keyLight = new THREE.PointLight(0xff6a3d, 2.2, 45);
  keyLight.position.set(8, 7, 10);
  const rimLight = new THREE.PointLight(0x2f68d8, 1.6, 45);
  rimLight.position.set(-9, -6, 8);
  scene.add(ambient, keyLight, rimLight);

  // Bentuk kelopak sakura 3D tipis memakai satu InstancedMesh (hanya 1 draw-call!)
  const bentuk = new THREE.Shape();
  bentuk.moveTo(0, 0);
  bentuk.bezierCurveTo(0.22, 0.16, 0.24, 0.48, 0.05, 0.62);
  bentuk.lineTo(0, 0.52);
  bentuk.lineTo(-0.05, 0.62);
  bentuk.bezierCurveTo(-0.24, 0.48, -0.22, 0.16, 0, 0);
  const geoKelopak = new THREE.ShapeGeometry(bentuk, 5);
  const matKelopak = new THREE.MeshStandardMaterial({
    color: 0xff9eb5,
    emissive: 0xff6a3d,
    emissiveIntensity: 0.18,
    roughness: 0.45,
    metalness: 0.05,
    side: THREE.DoubleSide,
    transparent: true,
    opacity: 0.72,
  });

  const jumlah = isMobile() ? 36 : 72;
  const kelopak = new THREE.InstancedMesh(geoKelopak, matKelopak, jumlah);
  const data = [];
  const dummy = new THREE.Object3D();
  for (let i = 0; i < jumlah; i++) {
    const item = {
      x: (Math.random() - 0.5) * 28,
      y: (Math.random() - 0.5) * 24,
      z: (Math.random() - 0.5) * 14 - 2,
      vx: (Math.random() - 0.5) * 0.008 + 0.004,
      vy: -(0.009 + Math.random() * 0.015),
      rx: Math.random() * Math.PI,
      ry: Math.random() * Math.PI,
      rz: Math.random() * Math.PI,
      vrx: (Math.random() - 0.5) * 0.014,
      vry: (Math.random() - 0.5) * 0.016,
      s: 0.45 + Math.random() * 0.65,
      fase: Math.random() * Math.PI * 2,
    };
    data.push(item);
  }
  scene.add(kelopak);

  // Grup ornamen 3D bergaya anime-editorial (cincin & kristal yang merespons scroll)
  const grup = new THREE.Group();
  const matCincin = new THREE.MeshBasicMaterial({
    color: 0xff6a3d,
    wireframe: true,
    transparent: true,
    opacity: 0.14,
  });
  const cincin = new THREE.Mesh(new THREE.TorusGeometry(4.4, 0.06, 8, 48), matCincin);
  cincin.rotation.x = Math.PI * 0.34;
  grup.add(cincin);

  const matKristal = new THREE.MeshStandardMaterial({
    color: 0x2f68d8,
    emissive: 0x2f68d8,
    emissiveIntensity: 0.12,
    wireframe: true,
    transparent: true,
    opacity: 0.18,
  });
  const kristal = new THREE.Mesh(new THREE.OctahedronGeometry(2.3, 0), matKristal);
  grup.add(kristal);
  grup.position.set(isMobile() ? 2.2 : 6.2, 0.8, isMobile() ? -7.5 : -5);
  grup.scale.setScalar(isMobile() ? 0.68 : 1);
  scene.add(grup);

  // Sinkronisasi warna 3D dengan mode Terang / Gelap
  const warnaTema = () => {
    const gelap =
      document.documentElement.dataset.tema === "dark" ||
      (!document.documentElement.dataset.tema && matchMedia("(prefers-color-scheme: dark)").matches);
    matKelopak.color.setHex(gelap ? 0xffa6bd : 0xff7b9c);
    matKelopak.emissiveIntensity = gelap ? 0.24 : 0.08;
    matKelopak.opacity = gelap ? 0.72 : 0.55;
    matCincin.opacity = gelap ? 0.18 : 0.12;
    matKristal.opacity = gelap ? 0.22 : 0.13;
  };
  warnaTema();
  window.addEventListener("anitopia:tema", warnaTema);

  // Input scroll & pointer dengan smoothing (lerp)
  let targetScroll = 0;
  let smoothScroll = 0;
  let targetX = 0;
  let targetY = 0;
  let smoothX = 0;
  let smoothY = 0;

  const bacaScroll = () => {
    const maks = Math.max(document.documentElement.scrollHeight - window.innerHeight, 1);
    targetScroll = Math.min(Math.max(window.scrollY / maks, 0), 1);
  };
  bacaScroll();
  window.addEventListener("scroll", bacaScroll, { passive: true });
  window.addEventListener(
    "pointermove",
    (e) => {
      targetX = (e.clientX / window.innerWidth - 0.5) * 2;
      targetY = (e.clientY / window.innerHeight - 0.5) * 2;
    },
    { passive: true },
  );
  window.addEventListener("resize", () => {
    setUkuran();
    grup.position.x = isMobile() ? 2.2 : 6.2;
    grup.position.z = isMobile() ? -7.5 : -5;
    grup.scale.setScalar(isMobile() ? 0.68 : 1);
  });

  let rafId = 0;
  const mulai = performance.now();

  function render(sekarang) {
    if (document.hidden) {
      rafId = 0;
      return;
    }
    const t = (sekarang - mulai) * 0.001;
    smoothScroll += (targetScroll - smoothScroll) * 0.07;
    smoothX += (targetX - smoothX) * 0.05;
    smoothY += (targetY - smoothY) * 0.05;

    // Gerak kamera & objek 3D mengikuti scroll secara sinematik
    camera.position.x = smoothX * 0.9;
    camera.position.y = -smoothScroll * 4.2 - smoothY * 0.55;
    camera.position.z = 16 - Math.sin(smoothScroll * Math.PI) * 2.4;
    camera.lookAt(0, -smoothScroll * 3.2, -2);

    grup.position.y = 1.0 - smoothScroll * 5.2 + Math.sin(t * 0.9) * 0.35;
    grup.rotation.y = t * 0.25 + smoothScroll * Math.PI * 2.4;
    grup.rotation.x = smoothScroll * 1.4 + smoothY * 0.25;
    cincin.rotation.z = t * 0.18 - smoothScroll * 2.0;
    kristal.rotation.y = -t * 0.4;

    // Update seluruh kelopak dalam satu InstancedMesh
    for (let i = 0; i < jumlah; i++) {
      const p = data[i];
      p.x += p.vx + Math.sin(t * 0.9 + p.fase) * 0.008;
      p.y += p.vy - smoothScroll * 0.008;
      p.rx += p.vrx;
      p.ry += p.vry;
      if (p.y < -13) {
        p.y = 13;
        p.x = (Math.random() - 0.5) * 28;
      }
      if (p.x > 15) p.x = -15;
      dummy.position.set(p.x, p.y - smoothScroll * 2.5, p.z);
      dummy.rotation.set(p.rx, p.ry, p.rz + Math.sin(t + p.fase) * 0.4);
      dummy.scale.setScalar(p.s);
      dummy.updateMatrix();
      kelopak.setMatrixAt(i, dummy.matrix);
    }
    kelopak.instanceMatrix.needsUpdate = true;

    renderer.render(scene, camera);
    rafId = requestAnimationFrame(render);
  }

  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && !rafId) rafId = requestAnimationFrame(render);
  });

  rafId = requestAnimationFrame(render);
})();
