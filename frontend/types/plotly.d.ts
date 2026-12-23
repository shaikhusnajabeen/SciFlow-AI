declare module "plotly.js-dist-min" {
  export interface PlotlyHTMLElement extends HTMLDivElement {
    data?: unknown[];
    layout?: Record<string, unknown>;
  }

  export function newPlot(
    root: HTMLElement,
    data: Array<Record<string, unknown>>,
    layout?: Record<string, unknown>,
    config?: Record<string, unknown>
  ): Promise<PlotlyHTMLElement>;

  export function purge(root: HTMLElement): void;
  export namespace Plots {
    function resize(root: HTMLElement): void;
  }
}
