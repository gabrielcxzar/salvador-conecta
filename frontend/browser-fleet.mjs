// Smoke test da central de frota com vídeo sintético e provedor demo (sem chamadas pagas).
// Uso (servidores isolados já em execução):
//   FRONTEND_URL=http://127.0.0.1:5175 FLEET_FIXTURE=../backups/browser-fixture.mp4 node browser-fleet.mjs
// Variáveis opcionais: CHROME_PATH (padrão: Chrome do Windows; vazio usa o Chromium do Playwright), SCREENSHOT_DIR.
import { chromium } from 'playwright'
import { strict as assert } from 'node:assert'
import { existsSync } from 'node:fs'

const url = process.env.FRONTEND_URL || 'http://127.0.0.1:5175'
const fixture = process.env.FLEET_FIXTURE || '../backups/browser-fixture.mp4'
const chrome = process.env.CHROME_PATH ?? 'C:/Program Files/Google/Chrome/Application/chrome.exe'
const shots = process.env.SCREENSHOT_DIR
if (!existsSync(fixture)) throw new Error(`Fixture ausente: ${fixture}. Gere com: python scripts/create_demo_video.py`)

const browser = await chromium.launch({ headless: true, ...(chrome && existsSync(chrome) ? { executablePath: chrome } : {}) })
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } })
await context.route(/tile\.openstreetmap\.org/, route => route.abort())
const page = await context.newPage()
const errors = []
page.on('pageerror', e => errors.push(e.message))

await page.goto(url, { waitUntil: 'domcontentloaded' })
await page.getByText('Painel de operações').waitFor()
await page.getByRole('button', { name: 'Monitoramento da Frota' }).click()
await page.getByRole('radio', { name: 'Simulação' }).click()
await page.getByRole('button', { name: 'Novo envio' }).click()

// 1. Vídeo e declaração de conteúdo
await page.getByLabel('Vídeo MP4').setInputFiles(fixture)
await page.getByText(/6\.0 s · 640×360/).waitFor()
await page.getByText('Sintético ou encenado').click()

// 2. Trajeto desenhado por cliques no mapa (sem JSON nem coordenadas digitadas)
const map = page.getByTestId('route-map')
for (const [x, y] of [[120, 220], [260, 170], [380, 240]]) await map.click({ position: { x, y } })
await page.getByTestId('route-points').filter({ hasText: '3 pontos' }).waitFor()
await page.getByRole('button', { name: 'Desfazer' }).click()
await page.getByTestId('route-points').filter({ hasText: '2 pontos' }).waitFor()
await map.click({ position: { x: 380, y: 240 } })

// 3. Análise: Grok exige confirmação de privacidade (não enviamos ao Grok neste teste)
await page.getByText('Análise real · Grok').first().click()
await page.getByRole('button', { name: 'Enviar e processar' }).click()
await page.getByText('confirme a revisão de privacidade', { exact: false }).first().waitFor()
await page.locator('.upload-panel').getByText('Simulação', { exact: true }).click()
await page.locator('.upload-panel').getByLabel('Cenário simulado').selectOption('multiple')
await page.locator('.upload-panel summary').click()
await page.getByLabel('Intervalo entre frames (s)').fill('2')
await page.getByLabel('Máximo de frames').fill('3')
await page.getByTestId('sampling-summary').filter({ hasText: '3 frames' }).waitFor()
assert.equal(await page.locator('.upload-panel option[value=operational]').isDisabled(), true)
if (shots) await page.screenshot({ path: `${shots}/fleet-upload.png`, fullPage: true })
const [created] = await Promise.all([
  page.waitForResponse(r => r.url().endsWith('/api/v1/videos') && r.request().method() === 'POST'),
  page.getByRole('button', { name: 'Enviar e processar' }).click(),
])
const videoId = (await created.json()).video_id
await page.waitForResponse(r => r.url().endsWith('/api/v1/videos/' + videoId))

// Central: rótulos, progresso e eventos
await page.getByTestId('frames-progress').filter({ hasText: '3 / 3' }).waitFor({ timeout: 30000 })
for (const label of ['Análise simulada', 'Conteúdo sintético', 'Trajeto desenhado · não verificado']) await page.locator('.monitor-badges').getByText(label).waitFor()
await page.getByTestId('playback-note').filter({ hasText: 'não é transmissão' }).waitFor()
await page.locator('[data-testid=event-card]').nth(5).waitFor()
assert.equal(await page.locator('[data-testid=event-card]').count(), 6)
const start = await page.getByTestId('vehicle-position').textContent()

// Selecionar evento leva ao instante do vídeo, ao mapa e à evidência
await page.locator('[data-testid=event-card]').nth(2).click()
await page.getByTestId('current-time').filter({ hasText: '0:02.0' }).waitFor()
await page.getByText('EVENTO EM 0:02.0').waitFor()
await page.waitForFunction(() => Math.abs((document.querySelector('.video-stage video')?.currentTime ?? -1) - 2) < 0.05)
assert.notEqual(await page.getByTestId('vehicle-position').textContent(), start)
await page.locator('.evidence-frame img').waitFor()
await page.getByText('Frame amostrado em 0:02.0').waitFor()
await page.getByRole('button', { name: 'Próximo evento' }).click()
await page.locator('.event-detail h3').filter({ hasText: 'Descarte irregular' }).waitFor()
await page.getByRole('button', { name: 'Próximo evento' }).click()
await page.getByText('EVENTO EM 0:04.0').waitFor()
await page.waitForFunction(() => Math.abs((document.querySelector('.video-stage video')?.currentTime ?? -1) - 4) < 0.05)
await page.getByRole('button', { name: 'Ir para 0:00.0' }).click()
await page.getByText('EVENTO EM 0:00.0').waitFor()
await page.locator('.monitor-map path.leaflet-interactive').first().waitFor()
if (shots) await page.screenshot({ path: `${shots}/fleet-monitor.png`, fullPage: true })

// Separação: sessão simulada não aparece em Análise real
await page.getByRole('radio', { name: 'Análise real' }).click()
await page.getByText('Sessões reais', { exact: false }).waitFor()
await page.getByText('Nenhum vídeo com análise real', { exact: false }).waitFor()
await page.getByRole('radio', { name: 'Simulação' }).click()
await page.locator('[data-testid=session-card]').first().waitFor()
await page.getByTestId('frames-progress').filter({ hasText: '3 / 3' }).waitFor()

// Abrir a ocorrência do evento no painel
await page.locator('[data-testid=event-card]').first().click()
await page.getByRole('button', { name: 'Abrir ocorrência no painel' }).click()
await page.getByText('DETALHES DA OCORRÊNCIA').waitFor()
await page.getByText('frame 0.0 s', { exact: false }).first().waitFor()

assert.deepEqual(errors, [])
await context.close(); await browser.close()
console.log('Playwright frota: envio simplificado, trajeto desenhado, separação demo/real, eventos sincronizados com vídeo/mapa/evidência e abertura da ocorrência OK')
