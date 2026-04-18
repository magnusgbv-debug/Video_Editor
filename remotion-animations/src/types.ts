export interface BaseProps {
  durationSec: number;
}

export interface StatHighlightProps extends BaseProps {
  value: string;          // e.g. "87%", "$2M", "3.5x"
  label?: string;         // e.g. "of users prefer it"
  color?: string;
}

export interface BulletListProps extends BaseProps {
  items: string[];        // 2–5 items
  title?: string;
  color?: string;
}

export interface ComparisonBarProps extends BaseProps {
  left: { label: string; value: number };   // value 0–100
  right: { label: string; value: number };
  title?: string;
}

export interface StepSequenceProps extends BaseProps {
  steps: string[];        // 2–5 steps
  title?: string;
  color?: string;
}

export interface KeyPhraseProps extends BaseProps {
  text: string;           // the quotable sentence
  color?: string;
}

export interface LowerThirdProps extends BaseProps {
  name: string;
  title?: string;
  color?: string;
}

export interface WaveformPulseProps extends BaseProps {
  label?: string;
  color?: string;
}
