// With playwright and its Chromium installed, run node scripts/registration-browser.cjs.
const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require("playwright");

async function exercise(browser, late) {
  const page = await browser.newPage();
  page.setDefaultTimeout(4000);
  await page.route("**/*", route => {
    const file = new URL(route.request().url()).pathname.slice(1);
    if (!["index.html", "styles.css", "register.js"].includes(file)) return route.abort();
    return route.fulfill({ path: path.join(__dirname, "..", file) });
  });
  await page.addInitScript(() => {
    delete AbortSignal.timeout;
    window.requests = [];
    // Ignore cancellation deliberately so a response can race the next submission.
    window.fetch = (_, { signal }) => new Promise((resolve, reject) => {
      requests.push({ signal, reject, respond: status => resolve({
        status, json: async () => ({ message: "late error" }),
      }) });
    });
  });
  await page.goto("http://localhost/index.html");
  await page.clock.install();
  const submit = page.locator("#signup button");
  const phone = page.locator("#phone");
  async function send(number) {
    await phone.fill(number);
    await page.fill("#password", "test-password");
    await page.fill("#confirm-password", "test-password");
    await submit.click();
  }

  await page.click("#register");
  await send("13800000001");
  if (late === 201) await page.click("#dismiss");
  else await page.keyboard.press("Escape");
  await page.click("#register");
  assert.equal(await page.evaluate(() => requests[0].signal.aborted), true);
  assert.equal(await phone.inputValue(), "");
  assert(await phone.isEditable());
  assert(await submit.isEnabled());
  await send("13800000002");
  await page.evaluate(status => {
    if (status) requests[0].respond(status);
    else requests[0].reject(new Error("late failure"));
  }, late);
  assert.equal(await phone.inputValue(), "13800000002");
  assert(await submit.isDisabled());
  assert.equal(await phone.isEditable(), false);
  assert.equal(await page.textContent("#signup-error"), "");
  assert.equal(await page.evaluate(() => localStorage.getItem("warmPaw.registered")), null);
  assert(await page.isHidden("#registered"));

  if (late === 409) {
    await page.evaluate(() => {
      const { signal, reject } = requests[1];
      signal.addEventListener("abort", () => reject(signal.reason));
    });
    await page.clock.fastForward(10000);
    assert.match(await page.textContent("#signup-error"), /无法确认/);
    assert(await submit.isEnabled());
    assert(await phone.isEditable());
  } else {
    await page.evaluate(() => requests[1].respond(201));
    assert(await page.isVisible("#registered"));
    await page.clock.fastForward(11000);
    assert.equal(await page.evaluate(() => requests[1].signal.aborted), false);
  }
  await page.close();
}

(async () => {
  const browser = await chromium.launch();
  try {
    for (const late of [201, 409, null]) await exercise(browser, late);
    console.log("Registration browser checks passed");
  } finally {
    await browser.close();
  }
})();
