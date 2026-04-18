import React from "react";
import { Composition } from "remotion";
import { StatHighlight } from "./components/StatHighlight";
import { BulletList } from "./components/BulletList";
import { ComparisonBar } from "./components/ComparisonBar";
import { StepSequence } from "./components/StepSequence";
import { KeyPhrase } from "./components/KeyPhrase";
import { LowerThird } from "./components/LowerThird";
import { WaveformPulse } from "./components/WaveformPulse";
import {
  StatHighlightProps,
  BulletListProps,
  ComparisonBarProps,
  StepSequenceProps,
  KeyPhraseProps,
  LowerThirdProps,
  WaveformPulseProps,
} from "./types";
import { COLORS } from "./colors";

const FPS = 60;
const WIDTH = 1080;
const HEIGHT = 768; // top 40% of 1920 (40% × 1920 = 768)

const toDurationFrames = (durationSec: number) =>
  Math.max(60, Math.round(durationSec * FPS));

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="StatHighlight"
        component={StatHighlight}
        width={WIDTH}
        height={HEIGHT}
        fps={FPS}
        durationInFrames={300}
        calculateMetadata={async ({ props }) => ({
          durationInFrames: toDurationFrames((props as StatHighlightProps).durationSec ?? 5),
        })}
        defaultProps={
          {
            value: "87%",
            label: "of users prefer it",
            color: COLORS.yellow,
            durationSec: 5,
          } as StatHighlightProps
        }
      />

      <Composition
        id="BulletList"
        component={BulletList}
        width={WIDTH}
        height={HEIGHT}
        fps={FPS}
        durationInFrames={360}
        calculateMetadata={async ({ props }) => ({
          durationInFrames: toDurationFrames((props as BulletListProps).durationSec ?? 6),
        })}
        defaultProps={
          {
            items: ["First key insight", "Second key insight", "Third key insight"],
            title: "Key Points",
            color: COLORS.teal,
            durationSec: 6,
          } as BulletListProps
        }
      />

      <Composition
        id="ComparisonBar"
        component={ComparisonBar}
        width={WIDTH}
        height={HEIGHT}
        fps={FPS}
        durationInFrames={360}
        calculateMetadata={async ({ props }) => ({
          durationInFrames: toDurationFrames((props as ComparisonBarProps).durationSec ?? 6),
        })}
        defaultProps={
          {
            left: { label: "Before", value: 30 },
            right: { label: "After", value: 85 },
            title: "The Result",
            durationSec: 6,
          } as ComparisonBarProps
        }
      />

      <Composition
        id="StepSequence"
        component={StepSequence}
        width={WIDTH}
        height={HEIGHT}
        fps={FPS}
        durationInFrames={420}
        calculateMetadata={async ({ props }) => ({
          durationInFrames: toDurationFrames((props as StepSequenceProps).durationSec ?? 7),
        })}
        defaultProps={
          {
            steps: ["Identify the problem", "Analyze the data", "Take action"],
            title: "The Process",
            color: COLORS.purple,
            durationSec: 7,
          } as StepSequenceProps
        }
      />

      <Composition
        id="KeyPhrase"
        component={KeyPhrase}
        width={WIDTH}
        height={HEIGHT}
        fps={FPS}
        durationInFrames={300}
        calculateMetadata={async ({ props }) => ({
          durationInFrames: toDurationFrames((props as KeyPhraseProps).durationSec ?? 5),
        })}
        defaultProps={
          {
            text: "This changes everything we know about the industry.",
            color: COLORS.yellow,
            durationSec: 5,
          } as KeyPhraseProps
        }
      />

      <Composition
        id="LowerThird"
        component={LowerThird}
        width={WIDTH}
        height={HEIGHT}
        fps={FPS}
        durationInFrames={300}
        calculateMetadata={async ({ props }) => ({
          durationInFrames: toDurationFrames((props as LowerThirdProps).durationSec ?? 5),
        })}
        defaultProps={
          {
            name: "John Smith",
            title: "CEO & Co-Founder",
            color: COLORS.teal,
            durationSec: 5,
          } as LowerThirdProps
        }
      />

      <Composition
        id="WaveformPulse"
        component={WaveformPulse}
        width={WIDTH}
        height={HEIGHT}
        fps={FPS}
        durationInFrames={300}
        calculateMetadata={async ({ props }) => ({
          durationInFrames: toDurationFrames((props as WaveformPulseProps).durationSec ?? 5),
        })}
        defaultProps={
          {
            label: "Now playing",
            color: COLORS.teal,
            durationSec: 5,
          } as WaveformPulseProps
        }
      />
    </>
  );
};
