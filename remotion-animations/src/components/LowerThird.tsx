import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/google-fonts/Montserrat";
import { COLORS } from "../colors";
import { LowerThirdProps } from "../types";

const { fontFamily } = loadFont("normal", { weights: ["900"] });

const SHADOW = "0 2px 20px rgba(0,0,0,0.8)";

export const LowerThird: React.FC<LowerThirdProps> = ({ name, title, color = COLORS.teal }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const slam = spring({
    frame,
    fps,
    config: { damping: 10, stiffness: 350, mass: 0.7 },
    clamp: true,
  });

  const titleProgress = spring({
    frame: frame - 12,
    fps,
    config: { damping: 30, stiffness: 200 },
    clamp: true,
  });

  const translateY = (1 - slam) * 80;

  return (
    <AbsoluteFill
      style={{
        background: "transparent",
        display: "flex",
        alignItems: "flex-end",
        justifyContent: "flex-start",
        padding: "0 80px 80px",
      }}
    >
      <div
        style={{
          opacity: slam,
          transform: `translateY(${translateY}px)`,
        }}
      >
        {/* Accent bar */}
        <div
          style={{
            height: 5,
            width: 200,
            backgroundColor: color,
            borderRadius: 3,
            marginBottom: 14,
            boxShadow: `0 0 16px ${color}`,
          }}
        />

        <div
          style={{
            fontFamily,
            fontSize: 72,
            fontWeight: 900,
            color: COLORS.white,
            lineHeight: 1.1,
            textShadow: SHADOW,
          }}
        >
          {name}
        </div>

        {title && (
          <div
            style={{
              fontFamily,
              fontSize: 40,
              fontWeight: 900,
              color,
              marginTop: 6,
              opacity: titleProgress,
              textShadow: SHADOW,
              letterSpacing: 1,
            }}
          >
            {title}
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};
