import { Composition } from "remotion";
import { Video, type VideoProps } from "./Video";

const defaults: VideoProps = {
  title: "Sur Tech Info",
  vertical: true,
  variant: 1,
  scenes: [{ heading: "Preview", text: "Preview scene.", audio: "", frames: 90 }],
};

export const Root = () => (
  <Composition
    id="SurTechInfo"
    component={Video}
    defaultProps={defaults}
    fps={30}
    width={1080}
    height={1920}
    durationInFrames={90}
    calculateMetadata={({ props }) => ({
      durationInFrames: props.scenes.reduce((n, s) => n + s.frames, 0),
      width: props.vertical ? 1080 : 1920,
      height: props.vertical ? 1920 : 1080,
    })}
  />
);
