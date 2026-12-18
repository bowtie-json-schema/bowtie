import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { test, expect } from "@playwright/test";

import { serveRealWorldResults } from "./fixtures/realWorld";

const rows = ".rbars [data-impl]";
const fixture = JSON.parse(
  readFileSync(fileURLToPath(new URL("./fixtures/jsonschema-benchmark.json", import.meta.url)), "utf8"),
) as { impls: { id: string; lang: string; bowtie: string | null }[] };

test.beforeEach(async ({ page }) => {
  await serveRealWorldResults(page);
});

test("ranks every implementation and links back to the benchmark", async ({ page }) => {
  await page.goto("/#/benchmarks");
  await page.waitForSelector(rows);

  // the fixture has 30 implementations
  await expect(page.locator(rows)).toHaveCount(30);
  await expect(
    page.getByRole("link", { name: "jsonschema-benchmark", exact: true }),
  ).toHaveAttribute("href", "https://github.com/sourcemeta-research/jsonschema-benchmark");
  await expect(page.getByRole("link", { name: "workflow run" })).toHaveAttribute(
    "href",
    /actions\/runs\/39017500063$/,
  );
});

test("links an implementation Bowtie tests to its Bowtie page", async ({ page }) => {
  await page.goto("/#/benchmarks");
  await page.waitForSelector(rows);

  await expect(page.locator(`${rows}[data-impl="boon"] a`)).toHaveAttribute(
    "href",
    "#/implementations/rust-boon",
  );
  // corvus-rs has no Bowtie ID in the fixture, so it is not a link
  await expect(page.locator(`${rows}[data-impl="corvus-rs"] a`)).toHaveCount(0);
  await expect(page.locator(`${rows}[data-impl="corvus-rs"] .cchip`)).toHaveText("not in Bowtie");
});

test("keeps only the implementations at 100% on the chosen dialect", async ({ page }) => {
  await page.goto("/#/benchmarks/draft7");
  await page.waitForSelector(rows);
  await expect(page.getByText(/pass\s+every Bowtie test of Draft 7/)).toBeVisible({ timeout: 30000 });

  const passing = await page.locator(`${rows} .cchip`, { hasText: /^100%$/ }).count();
  expect(passing).toBeGreaterThan(0);
  expect(passing).toBeLessThan(30);

  await page.getByRole("button", { name: "Only 100% on Draft 7" }).click();

  await expect(page.locator(rows)).toHaveCount(passing);
  for (const chip of await page.locator(`${rows} .cchip`).all()) {
    await expect(chip).toHaveText("100%");
  }
});

test("peak memory is compared by the lowest memory, not the fastest", async ({ page }) => {
  await page.goto("/#/benchmarks");
  await page.waitForSelector(rows);

  await page.getByRole("button", { name: "Peak memory" }).click();

  await expect(page.locator(".rbars .c-val").first()).toHaveText("× the lowest memory");
  await expect(page.locator("#baseline option[value=fastest]")).toHaveText("The lowest memory on each schema");
  await expect(page.locator(".rbars")).not.toContainText("fastest");
});

test("without a dialect in the address, compliance is on 2020-12", async ({ page }) => {
  await page.goto("/#/benchmarks");
  await page.waitForSelector(rows);

  await expect(page.getByRole("button", { name: "Only 100% on Draft 2020-12" })).toBeVisible();
  await expect(page.getByLabel("Choose dialect")).toHaveValue("draft2020-12");
});

test("the dialect picker chooses which compliance counts", async ({ page }) => {
  await page.goto("/#/benchmarks/draft7");
  await page.waitForSelector(rows);

  await page.getByLabel("Choose dialect").selectOption("draft2020-12");

  await expect(page).toHaveURL(/#\/benchmarks\/draft2020-12$/);
  await expect(page.getByRole("button", { name: "Only 100% on Draft 2020-12" })).toBeVisible();
});

test("a dialect Bowtie does not know falls back to 2020-12, with a note", async ({ page }) => {
  for (const name of ["draft99", "v1"]) {
    await page.goto(`/#/benchmarks/${name}`);
    await page.waitForSelector(rows);

    await expect(page.getByRole("status")).toHaveText(
      `Bowtie has no dialect called “${name}”, so this shows Draft 2020-12.`,
    );
    await expect(page.locator(rows)).toHaveCount(30);
  }
});

test("changing the dialect drops the old dialect's compliance while the new one loads", async ({ page }) => {
  await page.goto("/#/benchmarks/draft7");
  await page.waitForSelector(rows);
  await expect(page.getByText(/pass\s+every Bowtie test of Draft 7/)).toBeVisible({ timeout: 30000 });
  await page.getByRole("button", { name: "Only 100% on Draft 7" }).click();
  await expect(page.locator(rows)).not.toHaveCount(30);

  // hold back every 2020-12 badge, so the page stays loading
  await page.route("**/compliance/draft2020-12.json", () => undefined);
  await page.getByLabel("Choose dialect").selectOption("draft2020-12");

  await expect(page.getByText("Loading Bowtie’s results for Draft 2020-12…")).toBeVisible();
  await expect(page.locator(rows)).toHaveCount(0);
  await expect(page.locator(".impl-list .cchip", { hasText: /%$/ })).toHaveCount(0);
});

test("choosing a schema in the matrix shows its detail", async ({ page }) => {
  await page.goto("/#/benchmarks");
  await page.waitForSelector(rows);

  await page.locator(".rmatrix tbody th button", { hasText: "geojson" }).click();

  await expect(page.locator("#schema-detail select")).toHaveValue("geojson");
  await expect(page.locator(".sbars [data-impl]").first()).toBeVisible();
});

test("an implementation Bowtie tests, but not on the dialect, says so and links to Bowtie", async ({ page }) => {
  // Bowtie tests boon, but not on Draft 3.
  await page.goto("/#/benchmarks/draft3");
  await page.waitForSelector(rows);

  await expect(page.locator(`${rows}[data-impl="boon"] .cchip`)).toHaveText("no Draft 3");
  await expect(page.locator(`${rows}[data-impl="boon"] a`)).toHaveAttribute("href", "#/implementations/rust-boon");
});

test("an implementation linked to an ID Bowtie does not know says so, and does not link to Bowtie", async ({ page }) => {
  const data = structuredClone(fixture);
  data.impls.find((i) => i.id === "boon")!.bowtie = "rust-no-such-implementation";
  await page.route("**/jsonschema-benchmark/data.json", (route) =>
    route.fulfill({ body: JSON.stringify(data), contentType: "application/json" }),
  );
  await page.goto("/#/benchmarks/draft3");
  await page.waitForSelector(rows);

  await expect(page.locator(`${rows}[data-impl="boon"] .cchip`)).toHaveText("unknown to Bowtie");
  await expect(page.locator(`${rows}[data-impl="boon"] a`)).toHaveCount(0);
});

test("a tip showing when a chart's link is followed does not come back with the page", async ({ page }) => {
  await page.setViewportSize({ width: 1360, height: 900 });
  await page.goto("/#/benchmarks");
  await page.waitForSelector(rows);

  const link = page.locator('.sbars [data-impl="boon"] a');
  await link.hover();
  await expect(page.locator(".chart-tip")).toBeVisible();
  await link.click();
  await page.waitForURL(/#\/implementations\//);

  // Back again with the pointer away from every chart, so that nothing hovers anything.
  await page.mouse.move(100, 600);
  await page.goBack();
  await page.waitForSelector(rows);
  await expect(page.locator(".chart-tip")).toHaveCount(0);
});

test.describe("on a phone", () => {
  test.use({ viewport: { width: 390, height: 844 } });

  test("the wide matrix scrolls inside its card instead of widening the page", async ({ page }) => {
    await page.goto("/#/benchmarks");
    await page.waitForSelector(rows);

    const sizes = await page.evaluate(() => {
      const box = document.querySelector(".matrix-scroll")!;
      return {
        card: box.closest(".card")!.getBoundingClientRect().width,
        box: box.getBoundingClientRect().width,
        scrolls: box.scrollWidth > box.clientWidth,
        content: document.querySelector(".center")!.scrollWidth,
      };
    });
    expect(sizes.box).toBeLessThan(sizes.card);
    expect(sizes.scrolls).toBe(true);
    // Bowtie's menu bar itself is a little wider than a phone (about 435 to
    // 470px), as on its other pages; the matrix alone would make the page
    // about 1,470px wide.
    expect(sizes.content).toBeLessThan(600);
  });
});

test("on a desktop the filters stay in view while the results scroll", async ({ page }) => {
  await page.setViewportSize({ width: 1360, height: 900 });
  await page.goto("/#/benchmarks");
  await page.waitForSelector(rows);

  // The results scroll in their own column; the rail with the filters does not move.
  await page.locator(".center").evaluate((center) => center.scrollTo(0, center.scrollHeight));
  await expect(page.locator(".card > header", { hasText: "How to read this" })).toBeInViewport();
  await expect(page.getByLabel("Choose dialect")).toBeInViewport();
  await expect(page.getByRole("button", { name: "Peak memory" })).toBeInViewport();
});

test("on a desktop the page is exactly the window's width", async ({ page }) => {
  await page.setViewportSize({ width: 1360, height: 900 });
  await page.goto("/#/benchmarks");
  await page.waitForSelector(rows);

  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(1360);
});

test.describe("a language filter", () => {
  const inLanguage = (lang: string) => fixture.impls.filter((i) => i.lang === lang).length;

  test("narrows the implementation list and every menu", async ({ page }) => {
    await page.goto("/#/benchmarks");
    await page.waitForSelector(rows);

    await page.locator(".filters .chip", { hasText: /^Rust$/ }).click();

    const rust = inLanguage("Rust");
    await expect(page.locator(".filters .impl-chip")).toHaveCount(rust);
    await expect(page.locator(rows)).toHaveCount(rust);
    // the fastest on each schema, then each Rust implementation
    await expect(page.locator("#baseline option")).toHaveCount(rust + 1);
    await expect(page.getByLabel("First implementation").locator("option")).toHaveCount(rust);
  });

  test("a pick it hides stops counting", async ({ page }) => {
    await page.goto("/#/benchmarks");
    await page.waitForSelector(rows);

    await page.locator(".filters .chip", { hasText: /^Rust$/ }).click();
    await page.locator(".filters .impl-chip", { hasText: "boon" }).click();
    await expect(page.locator(rows)).toHaveCount(1);

    // swap Rust for Python: boon is hidden, so every Python implementation shows
    await page.locator(".filters .chip", { hasText: /^Rust$/ }).click();
    await page.locator(".filters .chip", { hasText: /^Python$/ }).click();
    await expect(page.locator(rows)).toHaveCount(inLanguage("Python"));
  });
});

test.describe("a link", () => {
  test("keeps the filters in the address as they are chosen", async ({ page }) => {
    await page.goto("/#/benchmarks/draft7");
    await page.waitForSelector(rows);

    await page.getByRole("button", { name: "Peak memory" }).click();
    await page.locator(".filters .chip", { hasText: /^Rust$/ }).click();
    await page.locator(".filters .impl-chip", { hasText: "boon" }).click();

    await expect(page).toHaveURL(/#\/benchmarks\/draft7\?measure=memory&language=Rust&implementation=boon$/);
  });

  test("shows the view it names", async ({ page }) => {
    await page.goto("/#/benchmarks?measure=memory&language=Rust&order=spread&schema=geojson&scale=linear");
    await page.waitForSelector(rows);

    await expect(page.getByRole("button", { name: "Peak memory" })).toHaveAttribute("aria-pressed", "true");
    await expect(page.locator(".filters .chip", { hasText: /^Rust$/ })).toHaveAttribute("aria-pressed", "true");
    await expect(page.locator(rows)).toHaveCount(fixture.impls.filter((i) => i.lang === "Rust").length);
    await expect(page.locator(".card header select").first()).toHaveValue("spread");
    await expect(page.locator("#schema-detail select")).toHaveValue("geojson");
    await expect(page.getByRole("button", { name: "Log scale" })).toHaveAttribute("aria-pressed", "false");
  });

  test("passes over a language and a schema the results do not have", async ({ page }) => {
    await page.goto("/#/benchmarks?language=COBOL&schema=no-such-schema");
    await page.waitForSelector(rows);

    await expect(page.locator(rows)).toHaveCount(30);
    await expect(page.locator("#schema-detail select")).not.toHaveValue("no-such-schema");
  });

  test("keeps its filters when the dialect changes", async ({ page }) => {
    await page.goto("/#/benchmarks/draft7?measure=memory&language=Rust");
    await page.waitForSelector(rows);

    await page.getByLabel("Choose dialect").selectOption("draft2020-12");

    await expect(page).toHaveURL(/#\/benchmarks\/draft2020-12\?measure=memory&language=Rust$/);
    await expect(page.getByRole("button", { name: "Peak memory" })).toHaveAttribute("aria-pressed", "true");
  });

  test("to the page without filters clears them", async ({ page }) => {
    await page.goto("/#/benchmarks?measure=memory");
    await page.waitForSelector(rows);

    await page.evaluate(() => (location.hash = "#/benchmarks"));

    await expect(page.getByRole("button", { name: "Warm", exact: true })).toHaveAttribute("aria-pressed", "true");
    await expect(page).toHaveURL(/#\/benchmarks$/);
  });
});

test.describe("head to head", () => {
  test("compares the baseline first, when it is an implementation", async ({ page }) => {
    await page.goto("/#/benchmarks?baseline=boon");
    await page.waitForSelector(rows);

    await expect(page.getByLabel("First implementation")).toHaveValue("boon");
    await expect(page.getByLabel("Second implementation")).not.toHaveValue("boon");
  });

  test("compares the leader first, when the baseline is the fastest on each schema", async ({ page }) => {
    await page.goto("/#/benchmarks");
    await page.waitForSelector(rows);

    const leader = await page.locator(rows).first().getAttribute("data-impl");
    await expect(page.getByLabel("First implementation")).toHaveValue(leader!);
  });

  test("keeps a first pick over the baseline", async ({ page }) => {
    await page.goto("/#/benchmarks?baseline=boon&first=blaze");
    await page.waitForSelector(rows);

    await expect(page.getByLabel("First implementation")).toHaveValue("blaze");
  });
});
