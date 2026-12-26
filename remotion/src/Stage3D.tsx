import { Color3, Color4 } from "@babylonjs/core/Maths/math.color";
import { Vector3 } from "@babylonjs/core/Maths/math.vector";
import { ArcRotateCamera } from "@babylonjs/core/Cameras/arcRotateCamera";
import { DirectionalLight } from "@babylonjs/core/Lights/directionalLight";
import { Engine } from "@babylonjs/core/Engines/engine";
import { HemisphericLight } from "@babylonjs/core/Lights/hemisphericLight";
import { CreateTorus } from "@babylonjs/core/Meshes/Builders/torusBuilder";
import { CreateIcoSphere } from "@babylonjs/core/Meshes/Builders/icoSphereBuilder";
import { CreateCylinder } from "@babylonjs/core/Meshes/Builders/cylinderBuilder";
import { Scene } from "@babylonjs/core/scene";
import { StandardMaterial } from "@babylonjs/core/Materials/standardMaterial";
import type { Mesh } from "@babylonjs/core/Meshes/mesh";
import { useEffect, useRef, useState } from "react";
import { AbsoluteFill, useCurrentFrame, useDelayRender, useVideoConfig } from "remotion";

type World = { engine: Engine; scene: Scene; camera: ArcRotateCamera; rings: Mesh[]; core: Mesh; nodes: Mesh[] };

const build = (canvas: HTMLCanvasElement, hue: number, vertical: boolean): World => {
  const engine = new Engine(canvas, true, { preserveDrawingBuffer: true, stencil: false });
  const scene = new Scene(engine);
  scene.clearColor = new Color4(0.03, 0.043, 0.07, 1);
  const camera = new ArcRotateCamera("cam", 0, 1.2, 9, vertical ? new Vector3(0, 0.1, 0) : new Vector3(0, 0, 0), scene);
  new HemisphericLight("sky", new Vector3(0, 1, 0), scene).intensity = 0.55;
  const key = new DirectionalLight("key", new Vector3(-0.6, -1, -0.5), scene);
  key.intensity = 1.5;
  const mat = (name: string, h: number, s: number, v: number, glow: number) => {
    const m = new StandardMaterial(name, scene);
    m.diffuseColor = Color3.FromHSV(h % 360, s, v);
    m.specularColor = new Color3(0.7, 0.7, 0.7);
    m.specularPower = 90;
    m.emissiveColor = m.diffuseColor.scale(glow);
    return m;
  };
  const metal = mat("metal", hue, 0.35, 0.65, 0.05);
  const accent = mat("accent", hue, 0.85, 0.95, 0.35);
  const core = CreateIcoSphere("core", { radius: 0.85, subdivisions: 2, flat: true }, scene);
  core.material = accent;
  const rings = [1.5, 2.05, 2.6].map((r, i) => {
    const ring = CreateTorus(`ring${i}`, { diameter: r * 2, thickness: 0.13 - i * 0.025, tessellation: 96 }, scene);
    ring.material = metal;
    return ring;
  });
  const nodes = Array.from({ length: 12 }, (_, i) => {
    const node = CreateCylinder(`node${i}`, { diameter: 0.26, height: 0.12, tessellation: 24 }, scene);
    node.material = i % 3 ? metal : accent;
    node.parent = rings[i % 3];
    const a = (i / 12) * Math.PI * 2;
    const r = [1.5, 2.05, 2.6][i % 3];
    node.position.set(Math.cos(a) * r, 0, Math.sin(a) * r);
    return node;
  });
  return { engine, scene, camera, rings, core, nodes };
};

export const Stage3D = ({ hue, vertical }: { hue: number; vertical: boolean }) => {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [world, setWorld] = useState<World | null>(null);
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const { delayRender, continueRender } = useDelayRender();
  const [ready] = useState(() => delayRender("Babylon scene"));

  useEffect(() => {
    if (!canvas.current) return;
    const w = build(canvas.current, hue, vertical);
    let alive = true;
    w.scene.executeWhenReady(() => {
      if (alive) setWorld(w);
    });
    return () => {
      alive = false;
      w.engine.dispose();
    };
  }, [hue, vertical]);

  // Pure function of the frame number, so parallel rendering stays seamless.
  useEffect(() => {
    if (!world) return;
    const t = frame / fps;
    world.camera.alpha = t * 0.22;
    world.camera.beta = 1.25 + Math.sin(t * 0.3) * 0.15;
    world.camera.radius = vertical ? 13 : 9.5;
    world.camera.targetScreenOffset.x = vertical ? 0 : 2.4;
    world.rings.forEach((r, i) => r.rotation.set(0.5 + i * 0.7, t * (0.7 - i * 0.18), t * 0.25 * (i % 2 ? -1 : 1)));
    world.core.rotation.set(t * 0.4, t * 0.6, 0);
    world.core.scaling.setAll(1 + Math.sin(t * 2.2) * 0.04);
    world.scene.render();
    continueRender(ready);
  }, [world, frame, fps, vertical, ready, continueRender]);

  return (
    <AbsoluteFill>
      <canvas ref={canvas} width={width} height={height} style={{ width: "100%", height: "100%" }} />
      <AbsoluteFill style={{ background: "linear-gradient(rgba(8,11,18,.75), rgba(8,11,18,.05) 35%, rgba(8,11,18,.05) 60%, rgba(8,11,18,.85))" }} />
    </AbsoluteFill>
  );
};
