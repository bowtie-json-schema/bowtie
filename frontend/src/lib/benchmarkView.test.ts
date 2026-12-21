import { describe, expect, test } from "vitest";

import { type BenchmarkView, DEFAULT_VIEW, viewFromQuery, viewToQuery } from "./benchmarkView";

const parse = (query: string) => viewFromQuery(new URLSearchParams(query));

describe("viewToQuery", () => {
  test("the default view has an empty query", () => {
    expect(viewToQuery(DEFAULT_VIEW)).toBe("");
  });

  test("names only what differs from the default", () => {
    expect(viewToQuery({ ...DEFAULT_VIEW, metric: "memory", langs: ["Rust", "Go"] })).toBe(
      "measure=memory&language=Rust&language=Go",
    );
  });
});

describe("viewFromQuery", () => {
  test("an empty query is the default view", () => {
    expect(parse("")).toEqual(DEFAULT_VIEW);
  });

  test("reads back every choice a query names", () => {
    const view: BenchmarkView = {
      metric: "coldParse",
      baseline: "boon",
      onlyCompliant: true,
      langs: ["Rust", "C++"],
      chosen: ["boon", "blaze"],
      order: "spread",
      showMedian: true,
      schema: "geojson",
      logScale: false,
      first: "boon",
      second: "blaze",
    };
    expect(viewFromQuery(new URLSearchParams(viewToQuery(view)))).toEqual(view);
  });

  test("keeps the default for a measure or order the page does not have", () => {
    const view = parse("measure=speed&order=colour");
    expect(view.metric).toBe(DEFAULT_VIEW.metric);
    expect(view.order).toBe(DEFAULT_VIEW.order);
  });

  test("does not take a measure from the object prototype", () => {
    expect(parse("measure=toString").metric).toBe(DEFAULT_VIEW.metric);
  });
});
