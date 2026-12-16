// Eleven real dashboard perspectives, rendered against isolated authorized review data.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const settings = JSON.parse(
  fs.readFileSync(
    process.env.EQ_REVIEW_SETTINGS ||
      "/workspace/eq-visual-review-settings.json",
    "utf8",
  ),
);
const base = process.env.EQ_REVIEW_URL || "http://127.0.0.1:8069";
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.EQ_CHROMIUM || "/usr/bin/chromium",
    args: ["--no-sandbox"],
    headless: true,
  });
  try {
    const context = await browser.newContext();
    const response = await context.request.post(
      `${base}/web/session/authenticate`,
      {
        data: {
          jsonrpc: "2.0",
          method: "call",
          params: {
            db: settings.database,
            login: settings.login,
            password: settings.password,
          },
        },
      },
    );
    assert((await response.json()).result?.uid);
    const rpc = async (method, args, kwargs = {}) => {
      const response = await context.request.post(
        `${base}/web/dataset/call_kw/equipment.operation.dashboard/${method}`,
        {
          data: {
            jsonrpc: "2.0",
            method: "call",
            params: {
              model: "equipment.operation.dashboard",
              method,
              args,
              kwargs,
            },
          },
        },
      );
      const payload = await response.json();
      assert(!payload.error, JSON.stringify(payload.error));
      return payload.result;
    };
    const fields = await rpc("fields_get", [["perspective"], ["selection"]], {context: {lang: "ar_001"}});
    assert.equal(fields.perspective.selection.length, 11);
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const results = [];
    for (const [key, label] of fields.perspective.selection) {
      const id = await rpc("create", [{ perspective: key }]);
      await page.goto(`${base}/odoo/action-${settings.dashboard_action}/${id}`);
      await page.locator(".o_equipment_overview").waitFor({ timeout: 60000 });
      const field = page.locator('.o_field_widget[name="perspective"]');
      const select = field.locator("select");
      if (await select.count()) {
        assert.equal(await select.inputValue(), key);
      } else if (await field.locator("input").count()) {
        assert.equal(await field.locator("input").inputValue(), label);
      } else {
        assert.equal((await field.innerText()).trim(), label);
      }
      if (key === "finance")
        assert(await page.locator(".o_equipment_finance").first().isVisible());
      if (key === "commercial")
        assert(
          await page
            .getByRole("button", { name: "عرض تسويات الاستئجار", exact: true })
            .isVisible(),
        );
      const width = await page.evaluate(() => ({
        width: innerWidth,
        scroll: document.documentElement.scrollWidth,
      }));
      assert(width.scroll <= width.width + 2);
      results.push({ perspective: key, rendered: "PASS" });
    }
    assert.deepEqual(errors, []);
    const result = { perspectives: results, browserExceptions: errors.length };
    fs.writeFileSync(
      path.resolve(
        __dirname,
        "../../docs/equipment_operations/evidence/visual-1.2/perspectives.json",
      ),
      JSON.stringify(result, null, 2),
    );
    console.log(JSON.stringify(result));
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
