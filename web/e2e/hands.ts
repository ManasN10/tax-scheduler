import { expect, type Locator, type Page } from "@playwright/test";

/** Two ways to use the app. Every main task runs with both. */
export interface Hand {
  name: string;
  press(target: Locator): Promise<void>;
  choose(select: Locator, option: string): Promise<void>;
}

export const mouse = (): Hand => ({
  name: "mouse",
  press: (target) => target.click(),
  choose: async (select, option) => {
    await select.selectOption({ label: option });
  },
});

/** Never touches the mouse: it presses Tab until the target has focus, as a person would. */
export const keyboard = (page: Page): Hand => {
  async function tabTo(target: Locator) {
    await expect(target).toBeVisible();
    await expect(target).toBeEnabled();
    for (let presses = 0; presses < 250; presses++) {
      if (await target.evaluate((e) => e === document.activeElement)) return;
      await page.keyboard.press("Tab");
    }
    throw new Error(`Tab never reached ${target}`);
  }
  return {
    name: "keyboard",
    press: async (target) => {
      await tabTo(target);
      await page.keyboard.press("Enter");
    },
    choose: async (select, option) => {
      await tabTo(select);
      const labels = await select.locator("option").allTextContents();
      const wanted = labels.indexOf(option);
      expect(wanted, `${option} is in the list`).toBeGreaterThanOrEqual(0);
      const current = await select.evaluate((e: HTMLSelectElement) => e.selectedIndex);
      const key = wanted > current ? "ArrowDown" : "ArrowUp";
      for (let i = 0; i < Math.abs(wanted - current); i++) await page.keyboard.press(key);
      await expect(select.locator("option:checked")).toHaveText(option);
    },
  };
};
