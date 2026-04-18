import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/google-fonts/Montserrat";
import { COLORS } from "../colors";
import { ComparisonBarProps } from "../types";

const { fontFamily } = loadFont("normal", { weights: ["900"] });

const SHADOW = "0 2px 20px rgba(0,0,0,0.8)";
const BAR_MAX_HEIGHT = 300;

interface BarColumnProps {
  label: string;
  value: number;
  color: string;
  frame: number;
  fps: number;
  delay?: number;
}

const BarColumn: React.FC<BarColumnProps> = ({ label, value, color, frame, fps, delay = 0 }) => {
  const slam = spring({
    frame: frame - delay,
    fps,
    config: { damping: 8, stiffness: 350, mass: 0.7 },
    clamp: true,
  });

  const barHeight = (value / 100) * BAR_MAX_HEIGHT * slam;
  const displayValue = Math.round(value * slam);

  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 12,
        flex: 1,
      }}
    >
      <div
        style={{
          fontFamily,
          fontSize: 80,
          fontWeight: 900,
          color,
          opacity: slam,
          textShadow: SHADOW,
          minHeight: 90,
          display: "flex",
          alignItems: "flex-end",
        }}
      >
        {displayValue}%
      </div>

      <div
        style={{
          width: 140,
          height: BAR_MAX_HEIGHT,
          background: "rgba(255,255,255,0.08)",
          borderRadius: 10,
          display: "flex",
          alignItems: "flex-end",
          overflow: "hidden",
          border: `2px solid rgba(255,255,255,0.15)`,
        }}
      >
        <div
          style={{
            width: "100%",
            height: barHeight,
            background: `linear-gradient(to top, ${color}, ${color}cc)`,
            borderRadius: 8,
            boxShadow: `0 -8px 30px ${color}88`,
          }}
        />
      </div>

      <div
        style={{
          fontFamily,
          fontSize: 40,
          fontWeight: 900,
          color: COLORS.white,
          opacity: slam,
          textShadow: SHADOW,
          textAlign: "center",
        }}
      >
        {label}
      </div>
    </div>
  );
};

export const ComparisonBar: React.FC<ComparisonBarProps> = ({ left, right }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill
      style={{
        background: "transparent",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: "40px 80px",
      }}
    >
      <div style={{ display: "flex", alignItems: "flex-end", gap: 48, width: "100%" }}>
        <BarColumn {...left} color={COLORS.orange} frame={frame} fps={fps} delay={0} />

        <div
          style={{
            fontFamily,
            fontSize: 56,
            fontWeight: 900,
            color: "rgba(255,255,255,0.5)",
            textShadow: SHADOW,
            paddingBottom: 80,
            flexShrink: 0,
          }}
        >
          VS
        </div>

        <BarColumn {...right} color={COLORS.teal} frame={frame} fps={fps} delay={8} />
      </div>
    </AbsoluteFill>
  );
};
