/** Walks through the demo and saves one picture per step. `make recording` joins them. */
import { chromium, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";

const [base = "http://localhost:22100", folder = "test-results/recording"] = process.argv.slice(2);
mkdirSync(folder, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env["CHROME_PATH"] || undefined });
let step = 0;
const shoot = async (page: Page) => {
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${folder}/${String(++step).padStart(2, "0")}.png` });
};
const open = async () =>
  (await browser.newContext({ viewport: { width: 1280, height: 800 } })).newPage();

const boss = await open();
await boss.goto(base);
await shoot(boss);
await boss.getByRole("button", { name: "Load the sample clinic" }).click();
await boss.getByRole("heading", { name: "Volunteer week" }).waitFor();
await shoot(boss);
await boss.getByRole("button", { name: "Fill the week" }).click();
await boss.getByRole("status").getByText("Filled all").waitFor();
await shoot(boss);
await boss
  .getByRole("group", { name: /^Reviewer/ })
  .first()
  .getByRole("button", { name: "One seat more" })
  .click();
await boss.getByText("now needs 2").waitFor();
await boss.getByRole("button", { name: "Fill the week" }).click();
await boss.getByRole("alert").getByText("No schedule can").waitFor();
await shoot(boss);

const preparer = await open();
await preparer.goto(base);
await preparer
  .getByRole("combobox", { name: "Preparer" })
  .selectOption({ label: "Cedar, Advanced" });
await preparer.getByRole("button", { name: "Start as this preparer" }).click();
await preparer.getByRole("link", { name: "Preparer" }).click();
await preparer.getByRole("button", { name: "Call next guest" }).click();
await preparer.getByRole("button", { name: /^Finish with/ }).waitFor();
await shoot(preparer);
await boss.getByRole("link", { name: "Check-in" }).click();
await boss.getByRole("table").waitFor();
await shoot(boss);
await browser.close();
