import { expect, type Page } from '@playwright/test'

/**
 * Chooses PANTHER `release` on the form, once the versions report has loaded, when the form
 * offers a choice. With one release there's none to make, and the form sends that one. The specs
 * that check a release's results name it, so the default's move to 20 changes none of them.
 */
export async function chooseRelease(page: Page, release: string) {
  // The footer lists the versions once the report has loaded.
  await expect(page.getByRole('contentinfo').getByRole('term').first()).toBeVisible()
  const group = page.getByRole('main').getByRole('radiogroup', { name: /panther release/i })
  if ((await group.count()) === 0) return
  // The radio itself is hidden behind its label, as Mantine draws it.
  await group.getByText(new RegExp(`^PANTHER ${release}( \\(default\\))?$`)).click()
  await expect(
    group.getByRole('radio', { name: new RegExp(`^PANTHER ${release}\\b`) })
  ).toBeChecked()
}
