import { AbsoluteFill, Audio, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Stage3D } from "./Stage3D";

export type Scene = { heading: string; text: string; audio: string; frames: number };
export type VideoProps = { title: string; vertical: boolean; variant: number; scenes: Scene[] };

export const HUES = [205, 160, 28, 265, 345, 185, 48, 225];

const SceneText = ({ scene, first, title, vertical }: { scene: Scene; first: boolean; title: string; vertical: boolean }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const words = scene.text.split(/\s+/);
  // Words are spread by length, a close match for the voice without a speech aligner.
  const lengths = words.map((w) => w.length + 2);
  const total = lengths.reduce((a, b) => a + b, 0);
  let before = 0;
  const starts = lengths.map((n) => {
    const at = (before / total) * (scene.frames - 10);
    before += n;
    return at;
  });
  const active = Math.max(0, starts.findLastIndex((s) => frame >= s));
  const page = Math.floor(active / 6) * 6;
  const enter = spring({ frame, fps, config: { damping: 16, stiffness: 120 } });
  return (
    <AbsoluteFill style={{ fontFamily: "Inter, 'DejaVu Sans', Arial, sans-serif", color: "white", padding: vertical ? "190px 80px 330px" : "80px 120px", justifyContent: "space-between" }}>
      <div style={{ transform: `translateY(${interpolate(enter, [0, 1], [70, 0])}px)`, opacity: enter, maxWidth: vertical ? "100%" : "58%" }}>
        <div style={{ fontSize: first ? (vertical ? 98 : 92) : vertical ? 82 : 76, fontWeight: 800, lineHeight: 1.05, letterSpacing: -2 }}>{first ? title : scene.heading}</div>
      </div>
      <div style={{ fontSize: vertical ? 62 : 54, fontWeight: 700, lineHeight: 1.3, textShadow: "0 4px 24px rgba(0,0,0,.8)" }}>
        {words.slice(page, page + 6).map((w, i) => (
          <span key={page + i} style={{ opacity: page + i <= active ? 1 : 0.35, marginRight: "0.28em", display: "inline-block" }}>{w}</span>
        ))}
      </div>
    </AbsoluteFill>
  );
};

export const Video = ({ title, vertical, variant, scenes }: VideoProps) => {
  let from = 0;
  return (
    <AbsoluteFill style={{ background: "#080b12" }}>
      <Stage3D hue={HUES[(variant - 1) % HUES.length]} vertical={vertical} />
      {scenes.map((s, i) => {
        const start = from;
        from += s.frames;
        return (
          <Sequence key={i} from={start} durationInFrames={s.frames}>
            {s.audio ? <Audio src={staticFile(s.audio)} /> : null}
            <SceneText scene={s} first={i === 0} title={title} vertical={vertical} />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
