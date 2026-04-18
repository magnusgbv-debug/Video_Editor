import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/google-fonts/Montserrat";
import { COLORS } from "../colors";
import { KeyPhraseProps } from "../types";

const { fontFamily } = loadFont("normal", { weights: ["900"] });

const SHADOW = "0 2px 20px rgba(0,0,0,0.8)";

export const KeyPhrase: React.FC<KeyPhraseProps> = ({ text, color = COLORS.yellow }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const words = text.split(" ");

  return (
    <AbsoluteFill
      style={{
        background: "transparent",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: "60px 80px",
      }}
    >
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          gap: "0 18px",
          lineHeight: 1.25,
        }}
      >
        {words.map((word, i) => {
          const slamScale = spring({
            frame: frame - i * 4,
            fps,
            config: { damping: 8, stiffness: 400, mass: 0.6 },
          });
          const opacity = spring({
            frame: frame - i * 4,
            fps,
            config: { damping: 40, stiffness: 200 },
            clamp: true,
          });
          const isEmphasis = i === 0 || i === words.length - 1;
          const fontSize = words.length <= 4 ? 90 : words.length <= 8 ? 74 : 64;
          return (
            <span
              key={i}
              style={{
                fontFamily,
                fontSize,
                fontWeight: 900,
                color: isEmphasis ? color : COLORS.white,
                textShadow: SHADOW,
                display: "inline-block",
                transform: `scale(${slamScale}) translateY(${(1 - slamScale) * -24}px)`,
                opacity,
                marginBottom: 8,
              }}
            >
              {word}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
