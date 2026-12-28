import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

async function check(page: Page, where: string) {
  await expect(page.locator(".loading")).toHaveCount(0);
  const { violations } = await new AxeBuilder({ page }).analyze();
  const found = violations.map((v) => `${v.impact}: ${v.id} on ${v.nodes[0]?.target.join(" ")}`);
  expect(found, where).toEqual([]);
}

test("axe finds nothing on any screen or dialog", async ({ page, request }) => {
  await request.post("/demo/reset");
  await page.goto("/week");
  await check(page, "role prompt");
  await page.goto("/");
  await page.getByText("What this model assumes").click();
  await check(page, "home");

  await page.getByRole("button", { name: "Load the sample clinic" }).click();
  await check(page, "week");
  await page.getByRole("button", { name: "Add volunteer" }).first().click();
  await check(page, "add volunteer");
  await page.keyboard.press("Escape");
  const reviewer = page.getByRole("group", { name: /^Reviewer/ }).first();
  await reviewer.getByRole("button", { name: "One seat more" }).click();
  await page.getByRole("button", { name: "Fill the week" }).click();
  await expect(page.getByRole("alert")).toContainText("No schedule can follow every rule");
  await check(page, "conflicts");

  await page.getByRole("link", { name: "Check-in" }).click();
  await check(page, "check-in");
  await page
    .getByRole("button", { name: /^Book Table/ })
    .first()
    .click();
  await check(page, "booking");
  await page.keyboard.press("Escape");
  await page.getByRole("table").getByRole("button", { name: /Guest/ }).first().click();
  await check(page, "guest");

  await page.goto("/");
  await page.getByRole("button", { name: "Start as this preparer" }).click();
  await page.getByRole("link", { name: "Preparer" }).click();
  await page.getByRole("button", { name: "Call next guest" }).click();
  await expect(page.getByRole("button", { name: /^Finish with/ })).toBeVisible();
  await check(page, "preparer");
});
