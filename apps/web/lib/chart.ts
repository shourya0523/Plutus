/** Chart port — UI never talks to a vendor chart API directly. */

export type SeriesPoint = { t: string; v: number };

export type TimeSeriesChartPort = {
  render: (el: HTMLElement, series: SeriesPoint[]) => void;
};

export const stubChart: TimeSeriesChartPort = {
  render(el, series) {
    el.textContent = series.map((p) => `${p.t}:${p.v}`).join(" | ") || "no series";
  },
};
