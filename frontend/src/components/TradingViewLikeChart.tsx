"use client";

import {
  ColorType,
  createChart,
  ISeriesApi,
  LineData,
  LineSeries,
  MouseEventParams,
  Time,
} from "lightweight-charts";
import { useEffect, useRef, useState } from "react";

export type ChartLine = {
  id: string;
  name: string;
  color: string;
  data: LineData<Time>[];
};

type HoverValue = {
  id: string;
  name: string;
  color: string;
  value: number | null;
};

type HoverState = {
  time: string;
  values: HoverValue[];
} | null;

type TradingViewLikeChartProps = {
  series: ChartLine[];
  height?: number;
};

function formatCrosshairTime(time?: Time): string {
  if (!time) {
    return "";
  }

  if (typeof time === "string") {
    return time;
  }

  if (typeof time === "number") {
    return new Date(time * 1000).toISOString().slice(0, 10);
  }

  return `${time.year}-${String(time.month).padStart(2, "0")}-${String(time.day).padStart(2, "0")}`;
}

export default function TradingViewLikeChart({
  series,
  height = 520,
}: TradingViewLikeChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [hoverState, setHoverState] = useState<HoverState>(null);

  useEffect(() => {
    if (!containerRef.current || series.length === 0) {
      return;
    }

    const container = containerRef.current;
    const chart = createChart(container, {
      width: container.clientWidth,
      height,
      layout: {
        background: { type: ColorType.Solid, color: "#ffffff" },
        textColor: "#334155",
      },
      grid: {
        vertLines: { color: "#e2e8f0" },
        horzLines: { color: "#e2e8f0" },
      },
      crosshair: {
        mode: 1,
      },
      rightPriceScale: {
        borderColor: "#cbd5e1",
      },
      timeScale: {
        borderColor: "#cbd5e1",
        timeVisible: true,
      },
      handleScroll: true,
      handleScale: true,
    });

    const chartSeries: Array<{ config: ChartLine; api: ISeriesApi<"Line"> }> = series.map((line) => {
      const lineApi = chart.addSeries(LineSeries, {
        title: line.name,
        color: line.color,
        lineWidth: 2,
      });
      lineApi.setData(line.data);
      return { config: line, api: lineApi };
    });

    chart.timeScale().fitContent();

    const onCrosshairMove = (param: MouseEventParams<Time>) => {
      if (!param.time) {
        setHoverState(null);
        return;
      }

      const values: HoverValue[] = chartSeries.map(({ config, api }) => {
        const rawData = param.seriesData.get(api) as { value?: number } | undefined;
        return {
          id: config.id,
          name: config.name,
          color: config.color,
          value: typeof rawData?.value === "number" ? rawData.value : null,
        };
      });

      setHoverState({
        time: formatCrosshairTime(param.time),
        values,
      });
    };

    chart.subscribeCrosshairMove(onCrosshairMove);

    const resizeObserver = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (!entry) {
        return;
      }

      const { width: nextWidth, height: nextHeight } = entry.contentRect;
      chart.applyOptions({
        width: Math.max(320, Math.floor(nextWidth)),
        height: Math.max(320, Math.floor(nextHeight)),
      });
    });
    resizeObserver.observe(container);

    return () => {
      resizeObserver.disconnect();
      chart.unsubscribeCrosshairMove(onCrosshairMove);
      chart.remove();
    };
  }, [height, series]);

  const latestValues: HoverValue[] = series.map((line) => {
    const latest = line.data[line.data.length - 1];
    const value = typeof latest?.value === "number" ? latest.value : null;
    return {
      id: line.id,
      name: line.name,
      color: line.color,
      value,
    };
  });

  const panelValues = hoverState?.values ?? latestValues;
  const panelTitle = hoverState ? hoverState.time : "最新";

  return (
    <div className="relative">
      <div ref={containerRef} style={{ width: "100%", height }} />
      <div className="pointer-events-none absolute right-2 top-2 max-h-[70%] w-[260px] overflow-auto rounded-md border border-slate-200 bg-white/95 p-2 text-xs shadow-sm">
        <p className="mb-1 font-semibold text-slate-700">{panelTitle}</p>
        <div className="space-y-1">
          {panelValues.map((item) => (
            <div key={item.id} className="grid grid-cols-[10px_1fr_auto] items-center gap-2">
              <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: item.color }} />
              <span className="truncate text-slate-600">{item.name}</span>
              <span className="font-medium text-slate-900">
                {item.value === null ? "--" : item.value.toFixed(2)}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

