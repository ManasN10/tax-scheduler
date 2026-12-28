import { expect, test } from "@playwright/test";

// This file runs first, while the database is still empty.
test("a visitor loads the sample clinic in one click", async ({ page, request }) => {
  expect((await (await request.get("/clinic")).json()).loaded).toBe(false);
  await page.goto("/");
  await expect(page.getByText("All data on this site is made up")).toBeVisible();
  await page.getByRole("button", { name: "Load the sample clinic" }).click();
  await expect(page.getByRole("heading", { name: "Volunteer week" })).toBeVisible();
  await expect(page.getByText("0 of 23 seats filled")).toBeVisible();
});
