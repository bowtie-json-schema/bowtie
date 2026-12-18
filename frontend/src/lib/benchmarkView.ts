import { type Baseline, type MetricKey, METRICS } from "./realWorldModel";

export type SchemaOrder = "name" | "docs" | "size" | "spread";

const ORDERS: SchemaOrder[] = ["name", "docs", "size", "spread"];

/**
 * What a reader chooses on the benchmarks page, as the page's address holds it
 * so that a view can be shared. The dialect is in the address's path instead.
 */
export interface BenchmarkView {
  metric: MetricKey;
  baseline: Baseline;
  onlyCompliant: boolean;
  /** Empty means every language. */
  langs: string[];
  /** Empty means every implementation the other filters leave. */
  chosen: string[];
  order: SchemaOrder;
  showMedian: boolean;
  /** Empty means the first schema. */
  schema: string;
  logScale: boolean;
  /** Empty means the leaders of the ranking. */
  first: string;
  second: string;
}

export const DEFAULT_VIEW: BenchmarkView = {
  metric: "warm",
  baseline: "fastest",
  onlyCompliant: false,
  langs: [],
  chosen: [],
  order: "name",
  showMedian: false,
  schema: "",
  logScale: true,
  first: "",
  second: "",
};

/**
 * The view an address's query asks for. Anything it does not name, or names
 * in a way the page has no meaning for, keeps its default; names of
 * languages, implementations and schemas are kept as given, and the page
 * passes over those its results do not have.
 */
export function viewFromQuery(query: URLSearchParams): BenchmarkView {
  const measure = query.get("measure");
  const order = query.get("order") as SchemaOrder | null;
  return {
    metric: measure && Object.hasOwn(METRICS, measure) ? (measure as MetricKey) : DEFAULT_VIEW.metric,
    baseline: query.get("baseline") || DEFAULT_VIEW.baseline,
    onlyCompliant: query.get("compliant") === "1",
    langs: query.getAll("language"),
    chosen: query.getAll("implementation"),
    order: order && ORDERS.includes(order) ? order : DEFAULT_VIEW.order,
    showMedian: query.get("medians") === "1",
    schema: query.get("schema") ?? "",
    logScale: query.get("scale") !== "linear",
    first: query.get("first") ?? "",
    second: query.get("second") ?? "",
  };
}

/** The query that asks for a view; what is at its default is left out, to keep links short. */
export function viewToQuery(view: BenchmarkView): string {
  const query = new URLSearchParams();
  if (view.metric !== DEFAULT_VIEW.metric) query.set("measure", view.metric);
  if (view.baseline !== DEFAULT_VIEW.baseline) query.set("baseline", view.baseline);
  if (view.onlyCompliant) query.set("compliant", "1");
  for (const lang of view.langs) query.append("language", lang);
  for (const id of view.chosen) query.append("implementation", id);
  if (view.order !== DEFAULT_VIEW.order) query.set("order", view.order);
  if (view.showMedian) query.set("medians", "1");
  if (view.schema) query.set("schema", view.schema);
  if (!view.logScale) query.set("scale", "linear");
  if (view.first) query.set("first", view.first);
  if (view.second) query.set("second", view.second);
  return query.toString();
}
