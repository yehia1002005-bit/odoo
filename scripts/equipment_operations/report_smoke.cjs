// Exercises native authenticated report routes on the isolated DEMO review database.
const fs = require("node:fs");
const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require("playwright");
const settings = JSON.parse(
  fs.readFileSync(
    process.env.EQ_REVIEW_SETTINGS ||
      "/workspace/eq-visual-review-settings.json",
    "utf8",
  ),
);
const base = process.env.EQ_REVIEW_URL || "http://127.0.0.1:8069";
const directory = path.resolve(
  __dirname,
  "../../docs/equipment_operations/evidence/visual-1.2",
);
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.EQ_CHROMIUM || "/usr/bin/chromium",
    headless: true,
    args: ["--no-sandbox"],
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
    async function rpc(model, method, args, kwargs = {}) {
      const response = await context.request.post(
        `${base}/web/dataset/call_kw/${model}/${method}`,
        {
          data: {
            jsonrpc: "2.0",
            method: "call",
            params: { model, method, args, kwargs },
          },
        },
      );
      const payload = await response.json();
      assert(!payload.error, JSON.stringify(payload.error));
      return payload.result;
    }
    fs.mkdirSync(directory, { recursive: true });
    const [equipment] = await rpc("maintenance.equipment", "read", [
      [settings.equipment_id],
      ["operation_qr_url", "operation_code"],
    ]);
    const contextQuery = encodeURIComponent(JSON.stringify({ lang: "ar_001" }));
    const html = await context.request.get(
      `${base}/report/html/equipment_operations_management.equipment_identity/${settings.equipment_id}?context=${contextQuery}`,
    );
    const markup = await html.text();
    const png = markup.match(/data:image\/png;base64,([^"\s]+)/);
    assert(png, "Native QR image missing");
    fs.writeFileSync(
      path.join(directory, "equipment-qr.png"),
      Buffer.from(png[1], "base64"),
    );
    const orders = await rpc(
      "equipment.operation.order",
      "search",
      [[["assignment_ids.equipment_id", "=", settings.equipment_id]]],
      { limit: 1 },
    );
    assert(orders.length, "DEMO work order missing");
    for (const [report, id, file] of [
      [
        "equipment_identity",
        settings.equipment_id,
        "equipment-identity-ar.pdf",
      ],
      ["work_order_summary", orders[0], "work-order-ar.pdf"],
    ]) {
      const response = await context.request.get(
        `${base}/report/pdf/equipment_operations_management.${report}/${id}?context=${contextQuery}`,
        { timeout: 120000 },
      );
      const body = await response.body();
      assert(
        response.ok() && body.subarray(0, 5).toString() === "%PDF-",
        `PDF failed: ${report}, ${response.status()}`,
      );
      fs.writeFileSync(path.join(directory, file), body);
    }
    const qrURL = new URL(equipment.operation_qr_url);
    const page = await context.newPage();
    await page.goto(base + qrURL.pathname);
    await page.locator(".o_equipment_identity").waitFor({ timeout: 60000 });
    const codeField = page.locator(
      '.o_equipment_workspace .o_field_widget[name="operation_code"]',
    );
    const input = codeField.locator("input");
    const visibleCode = (await input.count())
      ? await input.inputValue()
      : await codeField.innerText();
    assert.equal(visibleCode.trim(), equipment.operation_code);
    const outcome = {
      authenticated_pdf_routes: "PASS",
      qr_record_navigation: "PASS",
      qr_url: equipment.operation_qr_url,
      equipment_code: equipment.operation_code,
    };
    fs.writeFileSync(
      path.join(directory, "report-smoke.json"),
      JSON.stringify(outcome, null, 2),
    );
    console.log(JSON.stringify(outcome));
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
