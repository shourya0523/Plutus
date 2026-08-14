import { describe, expect, it } from "vitest";
import { stubChart, type SeriesPoint } from "./chart";

describe("chart adapter", () => {
  it("renders series through the port", () => {
    const el = { textContent: "" } as HTMLElement;
    const series: SeriesPoint[] = [{ t: "2024-01-02", v: 100 }];
    stubChart.render(el, series);
    expect(el.textContent).toContain("100");
  });
});
