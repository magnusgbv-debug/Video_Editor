import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig, random, spring } from "remotion";
import { loadFont } from "@remotion/google-fonts/Montserrat";
import { COLORS } from "../colors";
import { WaveformPulseProps } from "../types";

const { fontFamily } = loadFont("normal", { weights: ["900"] });

const SHADOW = "0 2px 20px rgba(0,0,0,0.8)";
const BAR_COUNT = 48;

export const WaveformPulse: React.FC<WaveformPulseProps> = ({ label, color = COLORS.teal }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enterProgress = spring({
    frame,
    fps,
    config: { damping: 8, stiffness: 300, mass: 0.5 },
    clamp: true,
  });

  const bars = Array.from({ length: BAR_COUNT }, (_, i) => {
    const baseHeight = random(`wh${i}`) * 0.6 + 0.2;
    const freq = random(`wf${i}`) * 2 + 0.5;
    const phase = random(`wp${i}`) * Math.PI * 2;
    const wave = Math.abs(Math.sin(frame * 0.06 * freq + phase));
    return (baseHeight * 0.4 + wave * 0.6) * enterProgress;
  });

  const labelProgress = spring({
    frame: frame - 15,
    fps,
    config: { damping: 30, stiffness: 200 },
    clamp: true,
  });

  return (
    <AbsoluteFill
      style={{
        background: "transparent",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 36,
      }}
    >
      <div
        style={{
          display: "flex",
          alignItems: "center",
          gap: 5,
          height: 240,
        }}
      >
        {bars.map((height, i) => {
          const barColor = COLORS.accent[i % COLORS.accent.length];
          return (
            <div
              key={i}
              style={{
                width: 14,
                height: `${height * 100}%`,
                backgroundColor: barColor,
                borderRadius: 7,
                opacity: 0.7 + height * 0.3,
                boxShadow: `0 0 8px ${barColor}`,
              }}
            />
          );
        })}
      </div>

      {label && (
        <div
          style={{
            fontFamily,
            fontSize: 64,
            fontWeight: 900,
            color: COLORS.white,
            opacity: labelProgress,
            textShadow: SHADOW,
            textAlign: "center",
            transform: `translateY(${(1 - labelProgress) * 20}px)`,
          }}
        >
          {label}
        </div>
      )}
    </AbsoluteFill>
  );
};
