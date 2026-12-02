import { useEffect, useRef, useState } from "react";

interface PollinateModelProps {
  frontView: boolean;
  sectionRef: React.RefObject<HTMLElement>;
}

export default function PollinateModel({ frontView, sectionRef }: PollinateModelProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const controller = useRef<{ setFrontView: (front: boolean) => void }>();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const lifetime = new AbortController();
    let dispose: (() => void) | undefined;
    const host = hostRef.current;
    const section = sectionRef.current;
    if (!host || !section) return;

    const onContextLost = () => setReady(false);
    const onContextRestored = () => setReady(true);
    import("./create-pollinate-scene").then(async ({ createPollinateScene }) => {
      const scene = await createPollinateScene(host, section, lifetime.signal);
      if (lifetime.signal.aborted) {
        scene.dispose();
        return;
      }
      controller.current = scene;
      dispose = scene.dispose;
      host.addEventListener("webglcontextlost", onContextLost, true);
      host.addEventListener("webglcontextrestored", onContextRestored, true);
      setReady(true);
    }).catch(() => { /* Keep the static views if WebGL is unavailable. */ });

    return () => {
      lifetime.abort();
      controller.current = undefined;
      host.removeEventListener("webglcontextlost", onContextLost, true);
      host.removeEventListener("webglcontextrestored", onContextRestored, true);
      dispose?.();
    };
  }, [sectionRef]);

  useEffect(() => { controller.current?.setFrontView(frontView); }, [frontView, ready]);

  return <div className={`pp-model ${ready ? "pp-model-ready" : ""}`}>
    <img
      className="pp-model-poster"
      src={frontView && !ready ? "/project-pollinate/bee-hotel-front.png" : "/project-pollinate/bee-hotel-render.png"}
      width="760"
      height="760"
      decoding="async"
      aria-hidden={ready}
      alt={frontView ? "Front view of the bee hotel and natural nesting reeds" : "Angled view of the bee hotel with a removable roof and natural nesting reeds"}
    />
    <div className="pp-model-canvas" ref={hostRef} role="img" aria-hidden={!ready} aria-label={frontView ? "Front view of the bee hotel assembly" : "Angled, interactive view of the bee hotel assembly"} />
  </div>;
}
