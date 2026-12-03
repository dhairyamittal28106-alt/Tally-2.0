const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");

async function checkDelivery(page) {
  const url = "http://127.0.0.1:8000";
  await page.goto(url);
  await page.getByRole("button", { name: "Create a workspace" }).click();
  await page.getByPlaceholder("Your business name").fill("Browser demo company");
  await page.getByPlaceholder("Full name").fill("Demo Owner");
  await page.getByPlaceholder("you@company.com").fill(crypto.randomUUID() + "@example.test");
  await page.getByLabel("Password", { exact: true }).fill(crypto.randomUUID());
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Create workspace", exact: true }).click();

  const openAssistant = page.getByRole("button", { name: /Ask Audit/ }).first();
  await openAssistant.waitFor();
  const accounts = await (await page.request.get(url + "/api/accounts")).json();
  const supplier = accounts.find(account => account.category === "supplier");
  const day = new Date().toLocaleDateString("en-CA");
  const response = await page.request.post(url + "/api/purchase-orders", {
    data: {
      supplier_id: supplier.id, order_date: day, expected_date: day,
      request_key: crypto.randomUUID(),
      items: [{ description: "Browser demo delivery", quantity: "2", rate: "5" }],
    },
  });
  assert.ok(response.ok(), await response.text());
  const order = await response.json();
  const transcript = "Receive 2 on " + order.number + " line 1 due " + day;
  await page.evaluate(text => {
    window.SpeechRecognition = class {
      start() {
        this.onresult({ results: [[{ transcript: text }]] });
        this.onend();
      }
      stop() {}
    };
  }, transcript);
  await openAssistant.click();
  await page.getByRole("button", { name: "Enable voice" }).click();
  await page.getByLabel("Start voice input").click();
  const composer = page.getByLabel("Message Audit");
  assert.equal(await composer.inputValue(), transcript);
  await composer.fill(transcript.replace("Receive 2", "Receive 1"));
  await page.getByLabel("Send message").click();
  const approve = page.getByRole("button", { name: "Post bill & receive delivery" });
  await approve.waitFor();
  async function getOrder() {
    const orders = await (await page.request.get(url + "/api/purchase-orders")).json();
    return orders.find(item => item.id === order.id);
  }
  assert.equal((await getOrder()).bills.length, 0);
  const confirmed = page.waitForResponse(result => result.url().endsWith("/confirm"));
  await approve.click();
  const result = await confirmed;
  assert.ok(result.ok(), await result.text());
  await page.getByText("Posted to your books", { exact: true }).last().waitFor();
  const saved = await getOrder();
  assert.equal(saved.status, "partially_billed");
  assert.equal(Number(saved.billed_total), 5);
  console.log("Browser onboarding, transcript correction and approved delivery passed.");
}

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.AUDIT_BROWSER });
  try {
    await checkDelivery(await browser.newPage());
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
