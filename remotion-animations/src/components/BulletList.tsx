import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont } from "@remotion/google-fonts/Montserrat";
import { COLORS } from "../colors";
import { BulletListProps } from "../types";

const { fontFamily } = loadFont("normal", { weights: ["900"] });

const SHADOW = "0 2px 20px rgba(0,0,0,0.8)";
const ITEM_DELAY = 18;

interface BulletItemProps {
  text: string;
  index: number;
  color: string;
  frame: number;
  fps: number;
}

const BulletItem: React.FC<BulletItemProps> = ({ text, index, color, frame, fps }) => {
  const delay = index * ITEM_DELAY;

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

  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: 20,
        opacity,
        transform: `scale(${slam}) translateX(${(1 - slam) * -40}px)`,
        marginBottom: 16,
      }}
    >
      <div
        style={{
          width: 12,
          height: 12,
          borderRadius: "50%",
          backgroundColor: color,
          flexShrink: 0,
          boxShadow: `0 0 12px ${color}`,
        }}
      />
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

export const BulletList: React.FC<BulletListProps> = ({ items, color = COLORS.teal }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill
      style={{
        background: "transparent",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        padding: "60px 80px",
      }}
    >
      {items.map((item, i) => (
        <BulletItem
          key={i}
          text={item}
          index={i}
          color={COLORS.accent[i % COLORS.accent.length]}
          frame={frame}
          fps={fps}
        />
      ))}
    </AbsoluteFill>
  );
};
