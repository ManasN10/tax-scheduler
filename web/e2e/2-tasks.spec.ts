import { expect, test, type Page } from "@playwright/test";
import { keyboard, mouse } from "./hands";

const button = (page: Page, name: string | RegExp) =>
  page.getByRole("button", { name, exact: typeof name === "string" });
const said = (page: Page) => page.getByRole("status");

for (const make of [mouse, keyboard]) {
  test.describe(`by ${make.name}`, () => {
    test.beforeEach(async ({ page, request }) => {
      await request.post("/demo/reset");
      await page.goto("/");
    });

    test("coordinator fills, changes and breaks the week", async ({ page }) => {
      const hand = make(page);
      await hand.press(button(page, "Load the sample clinic"));
      await hand.press(button(page, "Fill the week"));
      await expect(said(page)).toContainText("Filled all 23 seats");

      const chip = page.getByRole("button", { name: /move or remove$/ }).first();
      const label = (await chip.getAttribute("aria-label")) ?? "";
      const volunteer = label.replace(": move or remove", "");
      await hand.press(chip);
      await hand.press(button(page, "Take off this shift"));
      await expect(said(page)).toContainText(`${volunteer} is off`);
      await expect(page.getByText("22 of 23 seats filled")).toBeVisible();

      await hand.press(button(page, "Add volunteer"));
      await hand.press(page.getByRole("dialog").getByRole("button", { name: volunteer }));
      await expect(said(page)).toContainText(`${volunteer} is now on`);

      const shift = page.getByRole("group", { name: /^Reviewer/ }).first();
      await hand.press(shift.getByRole("button", { name: "One seat more" }));
      await expect(shift).toContainText("1 of 2");
      await hand.press(button(page, "Fill the week"));
      await expect(page.getByRole("alert")).toContainText("asks for 2 reviewers");
    });

    test("coordinator moves a volunteer to another shift", async ({ page }) => {
      const hand = make(page);
      await hand.press(button(page, "Load the sample clinic"));
      const [from, to] = [page.getByRole("group").nth(1), page.getByRole("group").nth(5)];
      await hand.press(from.getByRole("button", { name: "Add volunteer" }));
      await hand.press(page.getByRole("dialog").getByRole("button", { name: "Hazel" }));
      await expect(from).toContainText("Hazel");
      await hand.press(from.getByRole("button", { name: /^Hazel/ }));
      const place = (await to.getAttribute("aria-label")) ?? "";
      await hand.press(page.getByRole("dialog").getByRole("button", { name: place }));
      await expect(to).toContainText("Hazel");
      await expect(from).not.toContainText("Hazel");
    });

    test("check-in books, moves, cancels and greets guests", async ({ page }) => {
      const hand = make(page);
      await hand.press(button(page, "Check-in: book and greet"));
      await expect(page.getByText("5 waiting, 0 with a preparer")).toBeVisible();

      const open = page.getByRole("button", { name: /^Book Table/ }).first();
      await hand.press(open);
      const dialog = page.getByRole("dialog");
      await hand.choose(dialog.getByLabel("Language"), "Spanish");
      await hand.press(dialog.getByRole("button", { name: "Book" }));
      await expect(said(page)).toContainText("is booked at");
      const guest = /Guest \d+/.exec(await said(page).innerText())?.[0] ?? "";

      const onBoard = page.getByRole("table").getByRole("button", { name: guest });
      await hand.press(onBoard);
      const times = dialog.getByLabel("Move to");
      const target = (await times.locator("option").last().innerText()).trim();
      await hand.choose(times, target);
      await hand.press(dialog.getByRole("button", { name: "Move" }));
      await expect(said(page)).toContainText(`${guest} moved to`);

      await hand.press(onBoard);
      await hand.press(dialog.getByRole("button", { name: "Check in" }));
      await expect(page.getByText("6 waiting")).toBeVisible();
      await expect(page.getByRole("list", { name: "Waiting" })).toContainText(guest);

      const other = page
        .getByRole("table")
        .getByRole("button", { name: /Simple|Complex/ })
        .first();
      await hand.press(other);
      await hand.press(dialog.getByRole("button", { name: "Cancel appointment" }));
      await expect(said(page)).toContainText("is cancelled");

      await hand.press(button(page, "Add walk-in"));
      await expect(page.getByText("7 waiting")).toBeVisible();
    });

    test("preparer calls and finishes, coordinator returns a guest", async ({ page, browser }) => {
      const hand = make(page);
      await hand.choose(page.getByRole("combobox", { name: "Preparer" }), "Cedar, Advanced");
      await hand.press(button(page, "Start as this preparer"));
      await hand.press(page.getByRole("link", { name: "Preparer" }));
      await hand.press(button(page, "Call next guest"));
      await expect(said(page)).toContainText("to your table");
      const guest = /Guest \d+/.exec(await said(page).innerText())?.[0] ?? "";

      const boss = await (await browser.newContext()).newPage();
      await boss.goto("/");
      const bossHand = make(boss);
      await bossHand.press(button(boss, "Coordinator: plan the week"));
      await bossHand.press(boss.getByRole("link", { name: "Check-in" }));
      await bossHand.choose(boss.getByLabel("Who goes next"), "First come, first served");
      await bossHand.press(button(boss, `Return to front: ${guest}`));
      // The preparer's screen hears about it without a reload.
      await expect(button(page, "Call next guest")).toBeVisible();
      await expect(page.getByRole("listitem").first()).toContainText(guest);

      await hand.press(button(page, "Call next guest"));
      await hand.press(button(page, `Finish with ${guest}`));
      await expect(said(page)).toContainText(`${guest} is finished`);
      await boss.context().close();
    });
  });
}

test("dragging a volunteer onto a shift places them", async ({ page, request }) => {
  await request.post("/demo/reset");
  await page.goto("/");
  await button(page, "Load the sample clinic").click();
  const shift = page.getByRole("group").nth(1);
  await page.getByRole("listitem").filter({ hasText: "Hazel" }).dragTo(shift);
  await expect(shift).toContainText("Hazel");
  await expect(said(page)).toContainText("Hazel is now on");
});

test("a slot taken by someone else offers three open ones", async ({ page, browser }) => {
  await page.request.post("/demo/reset");
  await page.goto("/");
  await button(page, "Check-in: book and greet").click();
  const open = page.getByRole("button", { name: /^Book Table/ }).first();
  const name = (await open.getAttribute("aria-label")) ?? "";
  await open.click();

  const other = await (await browser.newContext()).newPage();
  await other.goto("/");
  await button(other, "Check-in: book and greet").click();
  await button(other, name).click();
  await other.getByRole("dialog").getByRole("button", { name: "Book" }).click();
  await expect(said(other)).toContainText("is booked at");
  await other.context().close();

  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Book" }).click();
  await expect(dialog).toContainText("That slot is taken");
  const offers = dialog.getByRole("listitem");
  await expect(offers).toHaveCount(3);
  await offers.first().getByRole("button").click();
  await expect(said(page)).toContainText("is booked at");
});

test("no screen scrolls sideways on a phone", async ({ page, request }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await request.post("/demo/reset");
  await page.goto("/");
  await button(page, "Load the sample clinic").click();
  await expect(page.getByRole("heading", { name: "Volunteer week" })).toBeVisible();
  for (const [path, heading] of [
    ["/", "Who should"],
    ["/week", "Volunteer week"],
    ["/check-in", "Check-in"],
  ] as const) {
    await page.goto(path);
    await expect(page.getByRole("heading", { name: heading }).first()).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth), path).toBe(390);
  }
});

test("the board is up to date by the time a move is announced", async ({ page, request }) => {
  await request.post("/demo/reset");
  // A slow connection: a click during the redraw would land on a button that's about to vanish.
  await page.route(/\/appointments\?/, async (route) => {
    await new Promise((wait) => setTimeout(wait, 800));
    await route.continue();
  });
  await page.goto("/");
  await button(page, "Check-in: book and greet").click();
  const guest = page
    .getByRole("table")
    .getByRole("button", { name: /^Guest/ })
    .first();
  const label = /Guest \d+/.exec(await guest.innerText())?.[0] ?? "";
  await guest.click();
  const times = page.getByRole("dialog").getByLabel("Move to");
  const last = (await times.locator("option").last().innerText()).trim();
  await times.selectOption({ label: last });
  await page.getByRole("dialog").getByRole("button", { name: "Move" }).click();
  await expect(said(page)).toContainText(`${label} moved to`);
  const time = last.split(",")[0] ?? "";
  const row = page.getByRole("row").filter({ has: page.getByRole("rowheader", { name: time }) });
  expect(await row.getByRole("button", { name: label, exact: false }).count()).toBe(1);
});
