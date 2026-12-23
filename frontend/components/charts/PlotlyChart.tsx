"use client";

import { useEffect, useRef } from "react";

interface PlotlyChartProps {
  data: Array<Record<string, unknown>>;
  layout?: Record<string, unknown>;
  height?: number;
}

export function PlotlyChart({ data, layout = {}, height = 340 }: PlotlyChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    let cancelled = false;
    let plotlyModule: typeof import("plotly.js-dist-min") | null = null;
    let resizeObserver: ResizeObserver | null = null;

    import("plotly.js-dist-min")
      .then((mod) => {
        if (cancelled || !containerRef.current) return;
        plotlyModule = mod;
        const mergedLayout: Record<string, unknown> = {
          autosize: true,
          margin: { l: 55, r: 24, t: 48, b: 52 },
          paper_bgcolor: "rgba(0,0,0,0)",
          plot_bgcolor: "#ffffff",
          font: { family: "Inter, ui-sans-serif, system-ui, sans-serif", size: 12 },
          ...layout,
        };
        return mod.newPlot(el, data, mergedLayout, {
          responsive: true,
          displaylogo: false,
          modeBarButtonsToRemove: ["lasso2d", "select2d"],
        });
      })
      .then(() => {
        if (cancelled || !containerRef.current || !plotlyModule) return;
        resizeObserver = new ResizeObserver(() => {
          if (containerRef.current && plotlyModule) {
            plotlyModule.Plots.resize(containerRef.current);
          }
        });
        resizeObserver.observe(containerRef.current);
      })
      .catch(() => {
        // Ignore transient dynamic import abort during fast unmount.
      });

    return () => {
      cancelled = true;
      resizeObserver?.disconnect();
      if (plotlyModule && el) {
        try {
          plotlyModule.purge(el);
        } catch {
          // Ignore cleanup errors on already-detached elements.
        }
      }
    };
  }, [data, layout]);

  return (
    <div
      ref={containerRef}
      style={{ height }}
      className="w-full overflow-hidden rounded-xl bg-white"
    />
  );
}
