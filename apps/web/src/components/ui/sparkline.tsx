"use client";

import { Line, LineChart, ResponsiveContainer } from "recharts";

export function Sparkline({
  values,
  stroke = "var(--brand-primary)",
}: {
  values: number[];
  stroke?: string;
}) {
  if (values.length < 2) return null;
  const data = values.map((value, index) => ({ index, value }));
  return (
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={data} margin={{ top: 4, right: 0, bottom: 0, left: 0 }}>
        <Line
          type="monotone"
          dataKey="value"
          stroke={stroke}
          strokeWidth={1.75}
          dot={false}
          isAnimationActive={false}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
