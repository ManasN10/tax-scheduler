import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

/** Waits for the screen's own heading first, so it never scans a page that is still changing. */
async function check(page: Page, where: string, heading: string) {
  await expect(page.locator("h1", { hasText: heading })).toBeVisible();
  const { violations } = await new AxeBuilder({ page }).analyze();
  const found = violations.map((v) => `${v.impact}: ${v.id} on ${v.nodes[0]?.target.join(" ")}`);
  expect(found, where).toEqual([]);
}

test("axe finds nothing on any screen or dialog", async ({ page, request }) => {
  await request.post("/demo/reset");
  await page.goto("/week");
  await check(page, "role prompt", "This screen is for");
  await page.goto("/");
  await page.getByText("What this model assumes").click();
  await check(page, "home", "Who should");

  await page.getByRole("button", { name: "Load the sample clinic" }).click();
  await check(page, "week", "Volunteer week");
  await page.getByRole("button", { name: "Add volunteer" }).first().click();
  await check(page, "add volunteer", "Volunteer week");
  await page.keyboard.press("Escape");
  const reviewer = page.getByRole("group", { name: /^Reviewer/ }).first();
  await reviewer.getByRole("button", { name: "One seat more" }).click();
  await page.getByRole("button", { name: "Fill the week" }).click();
  await expect(page.getByRole("alert")).toContainText("No schedule can follow every rule");
  await check(page, "conflicts", "Volunteer week");

  await page.getByRole("link", { name: "Check-in" }).click();
  await check(page, "check-in", "Check-in");
  await page
    .getByRole("button", { name: /^Book Table/ })
    .first()
    .click();
  await check(page, "booking", "Check-in");
  await page.keyboard.press("Escape");
  await page.getByRole("table").getByRole("button", { name: /Guest/ }).first().click();
  await check(page, "guest", "Check-in");

  await page.goto("/");
  await page.getByRole("button", { name: "Start as this preparer" }).click();
  await page.getByRole("link", { name: "Preparer" }).click();
  await page.getByRole("button", { name: "Call next guest" }).click();
  await expect(page.getByRole("button", { name: /^Finish with/ })).toBeVisible();
  await check(page, "preparer", "table");
});
