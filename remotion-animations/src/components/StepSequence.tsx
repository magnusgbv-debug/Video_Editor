import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/google-fonts/Montserrat";
import { COLORS } from "../colors";
import { StepSequenceProps } from "../types";

const { fontFamily } = loadFont("normal", { weights: ["900"] });

const SHADOW = "0 2px 20px rgba(0,0,0,0.8)";
const STEP_DELAY = 22;

interface StepItemProps {
  text: string;
  index: number;
  total: number;
  color: string;
  frame: number;
  fps: number;
}

const StepItem: React.FC<StepItemProps> = ({ text, index, total, color, frame, fps }) => {
  const delay = index * STEP_DELAY;

  const slam = spring({
    frame: frame - delay,
    fps,
    config: { damping: 8, stiffness: 400, mass: 0.6 },
  });

  const opacity = spring({
    frame: frame - delay,
    fps,
    config: { damping: 40, stiffness: 200 },
    clamp: true,
  });

  const isLast = index === total - 1;

  return (
    <div
      style={{
        display: "flex",
        alignItems: "flex-start",
        gap: 20,
        opacity,
        transform: `scale(${slam}) translateX(${(1 - slam) * -30}px)`,
        marginBottom: isLast ? 0 : 20,
      }}
    >
      <div
        style={{
          fontFamily,
          fontSize: 64,
          fontWeight: 900,
          color,
          textShadow: `0 2px 20px rgba(0,0,0,0.8), 0 0 20px ${color}88`,
          lineHeight: 1,
          flexShrink: 0,
          minWidth: 56,
        }}
      >
        {index + 1}.
      </div>

      <div
        style={{
          fontFamily,
          fontSize: 64,
          fontWeight: 900,
          color: COLORS.white,
          textShadow: SHADOW,
          lineHeight: 1.2,
          flex: 1,
        }}
      >
        {text}
      </div>
    </div>
  );
};

export const StepSequence: React.FC<StepSequenceProps> = ({ steps, color = COLORS.purple }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill
      style={{
        background: "transparent",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        padding: "50px 80px",
      }}
    >
      {steps.map((step, i) => (
        <StepItem
          key={i}
          text={step}
          index={i}
          total={steps.length}
          color={COLORS.accent[i % COLORS.accent.length]}
          frame={frame}
          fps={fps}
        />
      ))}
    </AbsoluteFill>
  );
};
