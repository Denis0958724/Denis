import Svg, { Circle, Line, Path, Rect } from 'react-native-svg';

import { glyphs, type IconName } from './glyphs';

export type { IconName } from './glyphs';

export interface IconProps {
  name: IconName;
  size?: number;
  color: string;
  strokeWidth?: number;
}

/** Architectural technical icon set (square caps, miter joins, solid mechanical accents). */
export function Icon({ name, size = 24, color, strokeWidth = 2 }: IconProps) {
  const common = {
    stroke: color,
    strokeWidth,
    strokeLinecap: 'square' as const,
    strokeLinejoin: 'miter' as const,
    fill: 'none',
  };
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" pointerEvents="none" aria-hidden>
      {glyphs[name].map((p, i) => {
        switch (p.t) {
          case 'path':
            return p.filled ? <Path key={i} d={p.d} fill={color} stroke="none" /> : <Path key={i} d={p.d} {...common} />;
          case 'circle':
            return p.dot ? (
              <Circle key={i} cx={p.cx} cy={p.cy} r={p.r} fill={color} />
            ) : (
              <Circle key={i} cx={p.cx} cy={p.cy} r={p.r} {...common} />
            );
          case 'rect':
            return p.filled ? (
              <Rect key={i} x={p.x} y={p.y} width={p.width} height={p.height} rx={p.rx} fill={color} stroke="none" />
            ) : (
              <Rect key={i} x={p.x} y={p.y} width={p.width} height={p.height} rx={p.rx} {...common} />
            );
          case 'line':
            return <Line key={i} x1={p.x1} y1={p.y1} x2={p.x2} y2={p.y2} {...common} />;
        }
      })}
    </Svg>
  );
}

export const deviceIcon = {
  powerbank: 'device-powerbank',
  power_station: 'device-station',
  laptop: 'device-laptop',
  smartphone: 'device-smartphone',
  tablet: 'device-tablet',
  router: 'device-router',
  ups: 'device-ups',
  rechargeable_lamp: 'device-lamp',
  battery_12v: 'device-battery',
  other: 'device-other',
} as const satisfies Record<string, IconName>;
