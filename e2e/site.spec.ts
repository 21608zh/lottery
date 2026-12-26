import { test, expect, type Page } from '@playwright/test'

const button = (page: Page, name: string) => page.getByRole('button', { name, exact: true })
const balls = (page: Page) => page.locator('.ball')
const values = (page: Page) => balls(page).allTextContents()
const action = async (page: Page, name: string) => {
  const response = page.waitForResponse(r => r.url().endsWith('generate'))
  await button(page, name).click()
  expect((await response).ok()).toBeTruthy()
  await expect(page.locator('.ticket')).toHaveAttribute('aria-busy','false')
}

test.beforeEach(async ({page}) => {
  await page.addInitScript(()=>{
    let text=''
    Object.defineProperty(navigator,'clipboard',{value:{
      writeText:async (data:string)=>{text=data}, readText:async ()=>text
    }})
  })
  await page.goto('/')
  await expect(balls(page)).toHaveCount(7)
})

test('锁号、上一组、日期、保留月日与双色球', async ({ page }) => {
  const initial = await values(page)
  await balls(page).first().click()
  await action(page, '换一组')
  await expect(page.locator('.locked')).toHaveText(initial[0])
  await button(page, '上一组').click()
  expect(await values(page)).toEqual(initial)
  await button(page, '全部解锁').click()
  await page.getByLabel('选号日期').fill('2024-02-29')
  await expect(page.getByText('回到今天')).toBeVisible()
  await page.getByRole('switch').click()
  await expect(page.locator('.locked')).toHaveText(['29','02'])
  await action(page, '双色球')
  await expect(page.locator('.front .ball')).toHaveCount(6)
  await expect(page.locator('.back .ball')).toHaveText('02')
  await action(page, '换一组')
  await expect(page.locator('.locked')).toHaveText(['29','02'])
})

test('生日、五行、心愿和机选的切换', async ({page}) => {
  await button(page, '生日密码').click()
  await page.getByLabel('你的生日').fill('2000-02-29')
  await action(page,'生成幸运号码')
  const first = await values(page)
  await action(page,'五行八卦')
  await expect(page.locator('.elementsInfo')).toContainText('卦')
  await button(page,'心愿选号').click()
  await page.getByLabel('写下你的心愿').fill('   ')
  await expect(button(page,'生成幸运号码')).toBeDisabled()
  await page.getByLabel('写下你的心愿').fill('去海边看日出')
  await action(page,'生成幸运号码')
  expect(await values(page)).not.toEqual(first)
  await action(page,'随缘机选')
  await action(page,'换一组')
  await button(page,'玩法说明').click()
  await expect(page.getByRole('dialog')).toContainText('01–35')
  await page.keyboard.press('Escape')
})

test('批量去重、剪贴板、持久收藏与移除', async ({page}) => {
  await action(page,'5 注')
  await expect(balls(page)).toHaveCount(35)
  await balls(page).first().click()
  await action(page,'10 注')
  await expect(page.locator('.locked')).toHaveCount(10)
  await button(page,'复制全部').click()
  const data = (await page.evaluate(() => navigator.clipboard.readText())).replaceAll('\r', '')
  expect(new Set(data.split('\n')).size).toBe(10)
  await button(page,'收藏第1注').click()
  await page.reload()
  await page.getByRole('button',{name:/我的收藏/}).click()
  await expect(page.locator('.savedRow p')).toHaveText(data.split('\n')[0])
  await button(page,'复制收藏1').click()
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(data.split('\n')[0])
  await button(page,'移除收藏1').click()
  await expect(page.getByRole('dialog')).toContainText('还没有收藏')
})

test('网络故障可恢复', async ({page}) => {
  await page.route('**/api/v1/generate',route=>route.abort(),{times:1})
  await button(page,'换一组').click()
  await expect(page.getByRole('status')).toContainText('重试')
  await expect(balls(page)).toHaveCount(7)
  await action(page,'换一组')
})

test('全部锁定时保留原票，解锁后可继续', async ({page}) => {
  await page.getByRole('switch').click()
  await expect(page.locator('.locked')).toHaveCount(2)
  for (let i=0; i<5; i++) {
    await page.locator('.ball:not(.locked)').first().click()
  }
  await expect(button(page,'换一组')).toBeDisabled()
  await button(page,'5 注').click()
  await expect(balls(page)).toHaveCount(7)
  await button(page,'清除手动锁号').click()
  await action(page,'5 注')
  await expect(page.locator('.locked')).toHaveCount(10)
})

test('小屏、桌面及十注票面无横向溢出', async ({page}) => {
  for (const width of [320,390,600,768,820,860,1024,1440]) {
    await page.setViewportSize({width,height:820})
    for (const n of [1,10]) {
      if (await balls(page).count() !== n*7) await action(page,n+' 注')
      expect(await page.evaluate(()=>document.body.scrollWidth)).toBeLessThanOrEqual(width)
      expect(await page.locator('.rowOfBalls').first().evaluate(el=>el.scrollWidth<=el.clientWidth+1)).toBeTruthy()
    }
  }
})
