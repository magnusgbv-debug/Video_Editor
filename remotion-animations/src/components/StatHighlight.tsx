import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { loadFont } from "@remotion/google-fonts/Montserrat";
import { COLORS } from "../colors";
import { StatHighlightProps } from "../types";

const { fontFamily } = loadFont("normal", { weights: ["900"] });

const SHADOW = "0 2px 20px rgba(0,0,0,0.8)";

export const StatHighlight: React.FC<StatHighlightProps> = ({
  value,
  label,
  color = COLORS.yellow,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const slam = spring({
    frame,
    fps,
    config: { damping: 8, stiffness: 400, mass: 0.7 },
  });

  const labelProgress = spring({
    frame: frame - 10,
    fps,
    config: { damping: 20, stiffness: 200 },
    clamp: true,
  });

  const translateY = interpolate(slam, [0, 1], [60, 0]);

  return (
    <AbsoluteFill
      style={{
        background: "transparent",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 16,
      }}
    >
      <div
        style={{
          fontFamily,
          fontSize: 160,
          fontWeight: 900,
          color,
          lineHeight: 1,
          transform: `scale(${slam}) translateY(${translateY}px)`,
          textShadow: `0 2px 40px rgba(0,0,0,0.9), 0 0 60px ${color}88`,
          letterSpacing: -4,
        }}
      >
        {value}
      </div>

      {label && (
        <div
          style={{
            fontFamily,
            fontSize: 48,
            fontWeight: 900,
            color: COLORS.white,
            opacity: labelProgress,
            textAlign: "center",
            textShadow: SHADOW,
            maxWidth: 900,
            padding: "0 60px",
            transform: `translateY(${(1 - labelProgress) * 20}px)`,
          }}
        >
          {label}
        </div>
      )}
    </AbsoluteFill>
  );
};
