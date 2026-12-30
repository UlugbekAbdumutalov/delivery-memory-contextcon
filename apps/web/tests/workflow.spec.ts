import { test, expect, Page } from "@playwright/test";
import { resolve } from "node:path";

async function enter(page: Page) {
  await page.goto("/");
  await page.getByRole("button", { name: "Open the review desk" }).click();
  await expect(
    page.getByRole("heading", { name: /^Investigations/, level: 1 }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Do the delivery quantities match?" }),
  ).toBeVisible();
  await expect(
    page.getByRole("list", { name: "How a review works" }),
  ).toBeVisible();
}
async function open(page: Page, title: string) {
  await page.getByRole("button", { name: new RegExp(title) }).click();
  await expect(
    page.getByRole("heading", { name: title, exact: true }),
  ).toBeVisible();
}
async function review(page: Page) {
  await page
    .getByRole("button", { name: "Review evidence", exact: true })
    .click();
  const dialog = page.getByRole("dialog");
  await dialog
    .getByLabel(
      "I checked this event’s quantity, identity, granularity and semantics.",
    )
    .check();
  await dialog
    .getByLabel(
      "I reviewed the shipment link, dispatch quantity and source references.",
    )
    .check();
  await dialog.getByRole("button", { name: "Save reviewed revision" }).click();
  await expect(dialog).not.toBeVisible();
}

test("governed conversion persists and is reused only within scope", async ({
  page,
}) => {
  await enter(page);
  await open(page, "The first packaging question");
  await review(page);
  await page
    .getByRole("button", { name: "Compare quantities", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Insufficient evidence to compare" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Propose a conversion" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Each source unit contains").fill("12");
  await dialog.getByLabel("Valid from", { exact: true }).fill("2026-01-01");
  await dialog.getByLabel("Valid until (blank = open end)").fill("2027-12-31");
  await dialog
    .getByLabel("Scope description")
    .fill(
      "Supplier S-01, item P-001, packaging V2 per the fictional specification.",
    );
  await dialog.getByRole("button", { name: "Save candidate" }).click();
  await expect(
    page.getByRole("heading", { name: "Shared knowledge", exact: true }),
  ).toBeVisible();
  await expect(page.getByText("candidate", { exact: true })).toBeVisible();
  await page.getByLabel("Demo session role").selectOption("approver");
  await page.getByRole("button", { name: "Review & approve sharing" }).click();
  await page
    .getByLabel(
      "I verified the source and scope, and approve team visibility and promotion.",
    )
    .check();
  await page
    .getByRole("button", { name: "Approve & queue publication" })
    .click();
  await expect(page.getByRole("dialog")).not.toBeVisible();
  await expect(async () => {
    await page.getByRole("button", { name: "Refresh", exact: true }).click();
    await expect(
      page.getByText("published · fixture", { exact: true }),
    ).toBeVisible();
  }).toPass({ timeout: 15000 });
  await page.getByRole("button", { name: "Investigations" }).click();
  await open(page, "Same item. A new session.");
  await review(page);
  await page
    .getByRole("button", { name: "Compare quantities", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "No recorded quantity difference" }),
  ).toBeVisible();
  await expect(
    page.getByText("PERSISTENT FIXTURE RECALL", { exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "3 Export", exact: true }).click();
  await page
    .getByLabel("I acknowledge the unresolved facts listed in this packet.")
    .check();
  await page.getByRole("button", { name: /Approve revision \d+/ }).click();
  await expect(
    page.getByRole("link", { name: "PDF", exact: true }),
  ).toBeVisible();
  const jsonLink = await page
    .getByRole("link", { name: "JSON", exact: true })
    .getAttribute("href");
  const packet = await page.request.get(jsonLink!);
  expect(packet.ok()).toBeTruthy();
  expect((await packet.json()).result.difference).toBe("0");
  await page.getByRole("button", { name: "All investigations" }).click();
  await open(page, "Another supplier, another pack");
  await review(page);
  await page
    .getByRole("button", { name: "Compare quantities", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Insufficient evidence to compare" }),
  ).toBeVisible();
  await expect(
    page.getByText("supplier_id mismatch", { exact: true }),
  ).toBeVisible();
});

test("partial receipt import completes exact totals and duplicate bytes do not repeat", async ({
  page,
}) => {
  await enter(page);
  await open(page, "A delivery in two parts");
  await review(page);
  await page
    .getByRole("button", { name: "Compare quantities", exact: true })
    .click();
  await expect(
    page.getByRole("heading", {
      name: "Recorded quantity difference",
      exact: true,
    }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Add evidence", exact: true }).click();
  await page
    .getByLabel("Source document", { exact: true })
    .setInputFiles(resolve("fixtures/files/receipt-2.pdf"));
  await page.getByRole("button", { name: "Queue extraction" }).click();
  await expect(page.getByRole("dialog")).not.toBeVisible();
  await page.getByRole("button", { name: /^1 Review/ }).click();
  await expect(page.getByText("RCV-1051-B", { exact: true })).toBeVisible({
    timeout: 15000,
  });
  await expect(
    page.getByRole("button", { name: "Confirm fields & shipment links" }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Confirm fields & shipment links" })
    .click();
  const checks = page.getByRole("dialog").getByRole("checkbox");
  for (let i = 0; i < (await checks.count()); i++) await checks.nth(i).check();
  await page.getByRole("button", { name: "Save reviewed revision" }).click();
  await page
    .getByRole("button", { name: "Compare quantities", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "No recorded quantity difference" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Add evidence", exact: true }).click();
  await page
    .getByLabel("Source document", { exact: true })
    .setInputFiles(resolve("fixtures/files/receipt-2.pdf"));
  await page.getByRole("button", { name: "Queue extraction" }).click();
  await expect(page.getByRole("status")).toContainText(
    "Identical bytes already linked",
  );
  await page.getByRole("button", { name: /^1 Review/ }).click();
  await expect(page.getByText("RCV-1051-B", { exact: true })).toHaveCount(1);
});

test("desk search, mobile layout and tenant isolation", async ({ page }) => {
  await enter(page);
  await page.getByLabel("Search investigations").fill("S-02");
  await expect(page.locator(".investigation-card")).toHaveCount(1);
  await page.getByRole("button", { name: "Table view", exact: true }).click();
  await expect(page.locator(".case-table tbody tr")).toHaveCount(1);
  await page.getByRole("button", { name: "Card view", exact: true }).click();
  await page.getByLabel("Search investigations").clear();
  await page.screenshot({
    path: resolve("docs/screenshots/operations-desk.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(
    page.getByRole("button", { name: "Approved", exact: true }),
  ).toBeInViewport({ ratio: 1 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: resolve("docs/screenshots/mobile-desk.png"),
    fullPage: true,
  });
  await page.getByRole("button", { name: "Settings", exact: true }).click();
  await page.getByLabel("Demo workspace").selectOption("demo-south");
  await page.getByRole("button", { name: "Investigations" }).click();
  await expect(
    page.getByRole("heading", { name: "No investigations here yet" }),
  ).toBeVisible();
});
