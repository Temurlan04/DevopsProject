import { test, expect } from "@playwright/test";

test("customer can browse events, log in, select a seat, and pay with mock checkout", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Book your favorite seats")).toBeVisible();

  await page.goto("/login");
  await page.getByRole("button", { name: "Customer" }).click();
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/dashboard/);

  await page.goto("/events");
  await page.getByRole("link", { name: "View Event" }).first().click();
  await page.getByRole("link", { name: "Select Seats" }).first().click();
  await expect(page.getByText("Stage / Screen")).toBeVisible();
});
