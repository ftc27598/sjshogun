import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

const EXPLORE_ANGLE = -0.62;

function printedMaterial(color: string) {
  const material = new THREE.MeshStandardMaterial({ color, roughness: 0.74, flatShading: true });
  material.onBeforeCompile = shader => {
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec3 cadPosition;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\ncadPosition = position;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", "#include <common>\nvarying vec3 cadPosition;")
      .replace("#include <color_fragment>", `
        #include <color_fragment>
        // Fade the illustrative print layers as they approach a pixel in height.
        float layer = cadPosition.z / 0.9;
        float grain = fract(sin(dot(floor(cadPosition * 0.9), vec3(12.9898, 78.233, 37.719))) * 43758.5453);
        float visibleLayer = 1.0 - smoothstep(0.18, 0.5, fwidth(layer));
        diffuseColor.rgb *= 0.97 + grain * 0.06 + sin(layer * 6.283185) * visibleLayer * 0.046;
      `);
  };
  return material;
}

function makeReeds() {
  // The rounded rim is part of the hollow profile. Vertex shading darkens the bore with depth.
  const profile = [
    [1, -1.38], [1, -0.014], [0.99, -0.004], [0.92, 0],
    [0.71, 0], [0.64, -0.009], [0.61, -0.032],
    [0.61, -0.12], [0.61, -0.32], [0.61, -1.36], [0, -1.36],
  ].map(([radius, y]) => new THREE.Vector2(radius, y));
  const geometry = new THREE.LatheGeometry(profile, 32);
  const brightness = [0.62, 0.82, 0.98, 1, 0.9, 0.56, 0.28, 0.08, 0.024, 0.012, 0.012];
  const positions = geometry.getAttribute("position");
  const colors = new Float32Array(positions.count * 3);
  for (let i = 0; i < positions.count; i++) {
    const segment = Math.floor(i / profile.length);
    const streak = 0.92 + 0.06 * Math.sin(segment * Math.PI / 4) + 0.06 * Math.cos(segment * Math.PI * 0.875);
    const value = brightness[i % profile.length] * streak;
    colors.set([value, value, value], i * 3);
  }
  geometry.setAttribute("color", new THREE.BufferAttribute(colors, 3));

  const material = new THREE.MeshStandardMaterial({ roughness: 0.92, vertexColors: true });
  const reeds = new THREE.InstancedMesh(geometry, material, 48);
  const reed = new THREE.Object3D();
  const colorsByReed = ["#bd8a4e", "#e5bf84", "#b17740", "#ddae6b", "#ebd19d", "#9f6c49"].map(color => new THREE.Color(color));
  let seed = 721;
  const random = () => {
    seed = (seed * 16807) % 2147483647;
    return seed / 2147483647;
  };

  // Show the 48 removable reeds assumed by the impact estimate.
  for (let row = 0; row < 6; row++) {
    for (let column = 0; column < 8; column++) {
      const index = row * 8 + column;
      const radius = 0.078 + random() * 0.018;
      const front = 0.74 - random() * 0.12;
      reed.position.set(
        (column - 3.5) * 0.205 + (random() - 0.5) * 0.022,
        -0.65 + row * 0.225 + (random() - 0.5) * 0.048,
        front,
      );
      reed.rotation.set(Math.PI / 2, random() * Math.PI * 2, 0);
      reed.scale.set(radius, (front + 0.68) / 1.38, radius * (0.92 + random() * 0.12));
      reed.updateMatrix();
      reeds.setMatrixAt(index, reed.matrix);
      reeds.setColorAt(index, colorsByReed[Math.floor(random() * colorsByReed.length)]);
    }
  }
  reeds.castShadow = true;
  reeds.receiveShadow = true;
  return reeds;
}

function makeContactShadow() {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 128;
  const ink = canvas.getContext("2d")!;
  const gradient = ink.createRadialGradient(64, 64, 2, 64, 64, 64);
  gradient.addColorStop(0, "rgba(0, 0, 0, .73)");
  gradient.addColorStop(0.42, "rgba(0, 0, 0, .38)");
  gradient.addColorStop(1, "rgba(0, 0, 0, 0)");
  ink.fillStyle = gradient;
  ink.fillRect(0, 0, 128, 128);
  const map = new THREE.CanvasTexture(canvas);
  const material = new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false });
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(3.9, 3.3), material);
  shadow.rotation.x = -Math.PI / 2;
  shadow.position.set(0, -0.82, 0);
  return { shadow, map };
}

// The housing and roof use the same solids as the delivered STL files.
export async function createPollinateScene(host: HTMLElement, section: HTMLElement, signal: AbortSignal) {
  signal.throwIfAborted();
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  let asset;
  try {
    asset = await new GLTFLoader().loadAsync("/project-pollinate/bee-hotel-assembly.glb");
  } catch (error) {
    renderer.dispose();
    throw error;
  }

  if (signal.aborted) {
    asset.scene.traverse(object => {
      if (object instanceof THREE.Mesh) {
        object.geometry.dispose();
        (Array.isArray(object.material) ? object.material : [object.material]).forEach(material => material.dispose());
      }
    });
    renderer.dispose();
    signal.throwIfAborted();
  }

  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  host.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const camera = new THREE.OrthographicCamera();
  const model = new THREE.Group();
  const housingMaterial = printedMaterial("#cbae87");
  const roofMaterial = printedMaterial("#859252");
  const originalMaterials = new Set<THREE.Material>();
  asset.scene.traverse(object => {
    if (!(object instanceof THREE.Mesh)) return;
    (Array.isArray(object.material) ? object.material : [object.material]).forEach(material => originalMaterials.add(material));
    object.material = object.name === "roof" ? roofMaterial : housingMaterial;
    object.castShadow = true;
    object.receiveShadow = true;
  });
  originalMaterials.forEach(material => material.dispose());
  asset.scene.rotation.x = -Math.PI / 2;
  asset.scene.scale.setScalar(0.01);
  asset.scene.position.set(0, -0.8, 0.75);
  model.add(asset.scene, makeReeds());
  const roof = asset.scene.getObjectByName("roof");
  const { shadow, map: shadowMap } = makeContactShadow();
  scene.add(shadow, model);

  scene.add(new THREE.HemisphereLight("#fff9e8", "#746b54", 1.65));
  const key = new THREE.DirectionalLight("#ffebcc", 2.45);
  key.position.set(-3, 5, 4);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  Object.assign(key.shadow.camera, { left: -2, right: 2, top: 2, bottom: -2, near: 2, far: 11 });
  key.shadow.normalBias = 0.012;
  key.shadow.bias = -0.00025;
  const rim = new THREE.DirectionalLight("#e8f1cf", 1.35);
  rim.position.set(3, 3, -2);
  scene.add(key, rim);

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let frame = 0;
  let active = false;
  let disposed = false;
  let frontView = false;
  let scrollProgress = 0;
  let azimuth = EXPLORE_ANGLE;
  let elevation = 0.29;
  let roofHeight = 0;
  const pointer = new THREE.Vector2();

  function draw() {
    frame = 0;
    if (disposed || !active || document.hidden) return;

    const explore = !frontView && !reducedMotion.matches;
    const targetAzimuth = frontView ? 0 : EXPLORE_ANGLE + (explore ? scrollProgress * 0.78 + pointer.x * 0.16 : 0);
    const targetElevation = frontView ? 0 : 0.29 + (explore ? pointer.y * 0.09 : 0);
    const targetRoofHeight = explore ? scrollProgress * 35 : 0;
    const easing = reducedMotion.matches ? 1 : 0.13;
    azimuth = THREE.MathUtils.lerp(azimuth, targetAzimuth, easing);
    elevation = THREE.MathUtils.lerp(elevation, targetElevation, easing);
    roofHeight = THREE.MathUtils.lerp(roofHeight, targetRoofHeight, easing);

    model.rotation.y = azimuth;
    shadow.rotation.z = azimuth;
    if (roof) roof.position.z = roofHeight;
    const centerY = 0.19 + roofHeight * 0.003;
    camera.position.set(0, centerY + Math.sin(elevation) * 6, Math.cos(elevation) * 6);
    camera.lookAt(0, centerY, 0);
    renderer.render(scene, camera);

    if (Math.abs(azimuth - targetAzimuth) > 0.001 ||
        Math.abs(elevation - targetElevation) > 0.001 ||
        Math.abs(roofHeight - targetRoofHeight) > 0.05) requestDraw();
  }

  function requestDraw() {
    if (!frame && !disposed && active) frame = requestAnimationFrame(draw);
  }

  function onScroll() {
    if (!active) return;
    scrollProgress = THREE.MathUtils.clamp(window.scrollY / Math.max(section.offsetHeight * 0.54, 1), 0, 1);
    requestDraw();
  }

  function onPointer(event: PointerEvent) {
    if (reducedMotion.matches || frontView || event.pointerType !== "mouse") return;
    const rect = host.getBoundingClientRect();
    pointer.set((event.clientX - rect.left) / rect.width - 0.5, (event.clientY - rect.top) / rect.height - 0.5);
    requestDraw();
  }

  function onLeave() {
    pointer.set(0, 0);
    requestDraw();
  }

  const resize = new ResizeObserver(() => {
    const { width, height } = host.getBoundingClientRect();
    if (!width || !height) return;
    renderer.setSize(width, height, false);
    const aspect = width / height;
    const halfHeight = Math.max(1.52, 1.53 / aspect);
    Object.assign(camera, {
      left: -halfHeight * aspect, right: halfHeight * aspect,
      top: halfHeight, bottom: -halfHeight, near: 0.1, far: 20,
    });
    camera.updateProjectionMatrix();
    requestDraw();
  });
  resize.observe(host);

  const visibility = new IntersectionObserver(([entry]) => {
    active = entry.isIntersecting;
    if (active) onScroll();
  }, { rootMargin: "100px" });
  visibility.observe(host);
  document.addEventListener("visibilitychange", requestDraw);
  window.addEventListener("scroll", onScroll, { passive: true });
  host.addEventListener("pointermove", onPointer);
  host.addEventListener("pointerleave", onLeave);
  renderer.domElement.addEventListener("webglcontextrestored", requestDraw);
  reducedMotion.addEventListener("change", requestDraw);

  return {
    setFrontView(front: boolean) {
      frontView = front;
      onLeave();
    },
    dispose() {
      disposed = true;
      cancelAnimationFrame(frame);
      resize.disconnect();
      visibility.disconnect();
      window.removeEventListener("scroll", onScroll);
      document.removeEventListener("visibilitychange", requestDraw);
      host.removeEventListener("pointermove", onPointer);
      host.removeEventListener("pointerleave", onLeave);
      renderer.domElement.removeEventListener("webglcontextrestored", requestDraw);
      reducedMotion.removeEventListener("change", requestDraw);
      const materials = new Set<THREE.Material>();
      scene.traverse(object => {
        if (object instanceof THREE.Mesh) {
          object.geometry.dispose();
          (Array.isArray(object.material) ? object.material : [object.material]).forEach(material => materials.add(material));
        }
        if (object instanceof THREE.InstancedMesh) object.dispose();
      });
      materials.forEach(material => material.dispose());
      key.shadow.dispose();
      shadowMap.dispose();
      renderer.dispose();
      renderer.domElement.remove();
    },
  };
}
