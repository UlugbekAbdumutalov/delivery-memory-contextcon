// Records real browser actions against the hosted fictional demo.
// The bottom caption is a video annotation, not simulated product output.
import { chromium, expect } from "@playwright/test";
import { mkdir, copyFile } from "node:fs/promises";
import { resolve } from "node:path";

const origin =
  process.env.DEMO_ORIGIN || "https://delivery-memory-contextcon.vercel.app";
const directory = resolve(".data/demo-recording");
await mkdir(directory, { recursive: true });
const browser = await chromium.launch({
  channel: "chrome",
  headless: true,
  slowMo: 450,
});
const context = await browser.newContext({
  viewport: { width: 1440, height: 1000 },
  recordVideo: { dir: directory, size: { width: 1440, height: 1000 } },
});
const page = await context.newPage();
page.setDefaultTimeout(30000);
const caption = async (text, seconds = 3) => {
  await page.evaluate((text) => {
    let label = document.getElementById("recording-caption");
    if (!label) {
      label = document.createElement("div");
      label.id = "recording-caption";
      label.style.cssText =
        "position:fixed;bottom:16px;left:250px;right:24px;padding:16px 22px;background:#211936f5;color:#f7f5fb;border:1px solid #9b80f6;border-radius:10px;font:600 19px Inter,Arial,sans-serif;z-index:2147483647;pointer-events:none;box-shadow:0 8px 40px #0008";
      document.body.append(label);
    }
    label.textContent = text;
  }, text);
  await page.waitForTimeout(seconds * 1000);
};
const open = async (title) => {
  await page.getByRole("button", { name: new RegExp(title) }).click();
  await expect(
    page.getByRole("heading", { name: title, exact: true }),
  ).toBeVisible();
};
const review = async () => {
  await page
    .getByRole("button", { name: "Review evidence", exact: true })
    .click();
  const dialog = page.getByRole("dialog");
  await caption("A person confirms the extracted quantities and source links.");
  const checks = dialog.getByRole("checkbox");
  for (let i = 0; i < (await checks.count()); i++) await checks.nth(i).check();
  await dialog.getByRole("button", { name: "Save reviewed revision" }).click();
};
let complete = false;
try {
  await page.goto(origin);
  await expect(
    page.getByRole("button", { name: "Open the review desk" }),
  ).toBeVisible();
  await caption(
    "Delivery Memory | Real recorded walkthrough using fictional data. No live Meko or model calls.",
    5,
  );
  await page.getByRole("button", { name: "Open the review desk" }).click();
  await expect(
    page.getByRole("heading", { name: "Do the delivery quantities match?" }),
  ).toBeVisible();
  await caption(
    "The goal: add documents, review quantities, then export an evidence packet.",
    5,
  );
  await open("The first packaging question");
  await caption(
    "Dispatch: 5 cases. Receipt: 60 each. Both quantities cite their original documents.",
    5,
  );
  await review();
  await page
    .getByRole("button", { name: "Compare quantities", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Insufficient evidence to compare" }),
  ).toBeVisible();
  await caption(
    "Different units stay unresolved until a supported packaging conversion is approved.",
    5,
  );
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
  await caption(
    "A proposed rule records supplier, item, packaging, dates and its source.",
  );
  await dialog.getByRole("button", { name: "Save candidate" }).click();
  await page.getByLabel("Demo session role").selectOption("approver");
  await page.getByRole("button", { name: "Review & approve sharing" }).click();
  await caption(
    "Human approval controls whether this scoped learning can be shared.",
  );
  await page
    .getByLabel(
      "I verified the source and scope, and approve team visibility and promotion.",
    )
    .check();
  await page
    .getByRole("button", { name: "Approve & queue publication" })
    .click();
  await page.getByRole("button", { name: "Refresh", exact: true }).click();
  await expect(
    page.getByText("published · fixture", { exact: true }),
  ).toBeVisible();
  await caption(
    "Published to persistent FIXTURE context. This is not a claim of verified Meko integration.",
    5,
  );
  await page
    .getByRole("button", { name: "Investigations", exact: true })
    .click();
  await open("Same item. A new session.");
  await review();
  await page
    .getByRole("button", { name: "Compare quantities", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "No recorded quantity difference" }),
  ).toBeVisible();
  await caption(
    "A fresh comparison retrieves the approved fixture rule: 5 cases equals 60 each.",
    5,
  );
  await page.getByRole("button", { name: "3 Export", exact: true }).click();
  await page
    .getByLabel("I acknowledge the unresolved facts listed in this packet.")
    .check();
  await page.getByRole("button", { name: /Approve revision \d+/ }).click();
  await expect(
    page.getByRole("link", { name: "PDF", exact: true }),
  ).toBeVisible();
  await caption(
    "Approve the exact revision. Its immutable PDF and JSON retain findings and sources.",
    5,
  );
  await page
    .getByRole("button", { name: "All investigations", exact: true })
    .click();
  await open("Another supplier, another pack");
  await review();
  await page
    .getByRole("button", { name: "Compare quantities", exact: true })
    .click();
  await expect(
    page.getByText("supplier_id mismatch", { exact: true }),
  ).toBeVisible();
  await caption(
    "A different supplier cannot inherit the conversion. The app shows why it was rejected.",
    5,
  );
  await caption(
    "Try the fictional demo at delivery-memory-contextcon.vercel.app | Live Meko verification remains pending.",
    6,
  );
  complete = true;
} finally {
  const video = page.video();
  await context.close();
  await browser.close();
  if (complete) {
    await mkdir(resolve("apps/web/public"), { recursive: true });
    await copyFile(await video.path(), resolve("apps/web/public/demo.webm"));
    console.log(
      "Recorded and verified the hosted fixture walkthrough: apps/web/public/demo.webm",
    );
  }
}
