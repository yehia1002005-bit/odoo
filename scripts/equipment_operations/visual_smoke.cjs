// Isolated review credentials are read from a local file, never embedded in source.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const { chromium } = require("playwright");
const settings = JSON.parse(
    fs.readFileSync(
        process.env.EQ_REVIEW_SETTINGS || "/workspace/eq-visual-review-settings.json",
        "utf8",
    ),
);
const base = process.env.EQ_REVIEW_URL || "http://127.0.0.1:8069";
const evidence = path.resolve(__dirname, "../../docs/equipment_operations/evidence/visual-1.2");
let browser;
async function rpc(context, model, method, args, kwargs = {}) {
    const response = await context.request.post(`${base}/web/dataset/call_kw/${model}/${method}`, {
        data: { jsonrpc: "2.0", method: "call", params: { model, method, args, kwargs } },
    });
    const body = await response.json();
    assert(!body.error, JSON.stringify(body.error));
    return body.result;
}
async function login(context, login, password) {
    const r = await context.request.post(`${base}/web/session/authenticate`, {
        data: {
            jsonrpc: "2.0",
            method: "call",
            params: { db: settings.database, login, password },
        },
    });
    const body = await r.json();
    assert(body.result?.uid, JSON.stringify(body.error));
}
async function noOverflow(page, label) {
    await page
        .waitForFunction(() => document.documentElement.scrollWidth <= innerWidth + 2, null, {
            timeout: 5000,
        })
        .catch(() => {});
    const sizes = await page.evaluate(() => ({
        width: innerWidth,
        scroll: document.documentElement.scrollWidth,
    }));
    assert(sizes.scroll <= sizes.width + 2, `${label} has root overflow: ${JSON.stringify(sizes)}`);
}
function number(s) {
    return Number(s.replace(/[^0-9.-]/g, ""));
}
(async () => {
    browser = await chromium.launch({
        executablePath: process.env.EQ_CHROMIUM || "/usr/bin/chromium",
        headless: true,
        args: ["--no-sandbox"],
    });
    const context = await browser.newContext({ viewport: { width: 1440, height: 1080 } });
    await login(context, settings.login, settings.password);
    const page = await context.newPage();
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    const read = async () =>
        (
            await rpc(context, "equipment.operation.dashboard", "read", [
                [settings.dashboard_id],
                [
                    "equipment_count",
                    "available_count",
                    "operating_count",
                    "maintenance_count",
                    "productive_hours",
                    "operating_hours",
                    "waiting_hours",
                    "downtime_hours",
                    "utilization_defined",
                    "availability_defined",
                    "utilization",
                    "availability",
                ],
            ])
        )[0];
    const expected = await read();
    const dashboardUrl = `${base}/odoo/action-${settings.dashboard_action}/${settings.dashboard_id}`;
    await page.goto(dashboardUrl);
    await page.locator(".o_equipment_overview").waitFor({ timeout: 90000 });
    assert.equal(await page.evaluate(() => getComputedStyle(document.body).direction), "rtl");
    for (const [selector, key] of [
        [".o_equipment_metric_navy", "equipment_count"],
        [".o_equipment_metric_green", "available_count"],
        [".o_equipment_metric_orange", "operating_count"],
        [".o_equipment_metric_blue", "maintenance_count"],
    ]) {
        assert.equal(
            number(await page.locator(`${selector} .o_equipment_metric_value`).innerText()),
            expected[key],
        );
    }
    const body = await page.locator(".o_equipment_dashboard").innerText();
    assert(body.includes("توزيع حالات المعدات") && body.includes("توزيع ساعات التشغيل"));
    assert(
        !body.includes("Where operating time goes") &&
            !body.includes("Equipment status distribution"),
    );
    assert.equal(
        (await page.locator(".o_equipment_hero_badge").innerText()).trim(),
        "نطاق التشغيل المصرح لك",
    );
    assert.equal(
        await page.locator('.o_field_widget[name="location_id"] input').getAttribute("placeholder"),
        "جميع مواقع التشغيل",
    );
    assert.equal(
        await page
            .locator('.o_field_widget[name="equipment_id"] input')
            .getAttribute("placeholder"),
        "جميع المعدات",
    );
    const contrast = await page.evaluate(() => {
        const luminance = (color) => {
            const channels = color
                .match(/[0-9.]+/g)
                .slice(0, 3)
                .map(Number)
                .map((x) => {
                    x /= 255;
                    return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4);
                });
            return channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722;
        };
        return [
            ".o_equipment_metric_green .o_equipment_metric_bottom",
            ".o_equipment_panel .o_equipment_eyebrow",
            ".o_equipment_legend button",
            ".o_equipment_capacity_intro p",
        ].map((selector) => ({
            selector,
            ratio:
                1.05 / (luminance(getComputedStyle(document.querySelector(selector)).color) + 0.05),
        }));
    });
    assert(
        contrast.every((item) => item.ratio >= 4.5),
        JSON.stringify(contrast),
    );
    await noOverflow(page, "Arabic desktop");
    await page.screenshot({
        path: path.join(evidence, "dashboard-ar-desktop.png"),
        fullPage: true,
    });
    await page.locator(".o_equipment_capacity_panel").scrollIntoViewIfNeeded();
    await page.screenshot({
        path: path.join(evidence, "dashboard-ar-desktop-details.png"),
        fullPage: true,
    });
    await page.locator(".o_equipment_hero").scrollIntoViewIfNeeded();
    // Live filter values must come from server onchange, not static UI figures.
    const input = page.locator('.o_field_widget[name="equipment_id"] input');
    await input.fill("5 طن");
    await page
        .locator(".o-autocomplete--dropdown-item")
        .filter({ hasText: "رافعة شوكية" })
        .first()
        .click();
    await page.waitForFunction(
        () =>
            document
                .querySelector(".o_equipment_metric_navy .o_equipment_metric_value")
                ?.textContent.trim() === "1",
    );
    await page.locator(".o_equipment_metric_green").click();
    await page.locator(".o_list_renderer").waitFor({ timeout: 30000 });
    assert.equal(await page.locator(".o_data_row").count(), 1);
    // Restore review scope after exercising the saved native action.
    await rpc(context, "equipment.operation.dashboard", "write", [
        [settings.dashboard_id],
        { equipment_id: false },
    ]);
    await page.goto(dashboardUrl);
    await page.locator(".o_equipment_overview").waitFor();
    await page.setViewportSize({ width: 834, height: 1194 });
    await noOverflow(page, "Arabic tablet");
    await page.screenshot({ path: path.join(evidence, "dashboard-ar-tablet.png"), fullPage: true });
    await page.setViewportSize({ width: 390, height: 844 });
    await noOverflow(page, "Arabic phone");
    await page.screenshot({ path: path.join(evidence, "dashboard-ar-mobile.png"), fullPage: true });
    await page.locator(".o_equipment_metrics").scrollIntoViewIfNeeded();
    await page.screenshot({
        path: path.join(evidence, "dashboard-ar-mobile-details.png"),
        fullPage: true,
    });
    await page.setViewportSize({ width: 1440, height: 1080 });
    await page.goto(`${base}/odoo/action-${settings.equipment_action}`);
    await page.locator(".o_equipment_asset_card").first().waitFor();
    assert.equal(await page.locator(".o_equipment_asset_card").count(), expected.equipment_count);
    assert(await page.locator(".o_equipment_state_broken").count());
    assert(await page.locator(".o_equipment_state_operating").count());
    assert(await page.locator(".o_equipment_state_maintenance").count());
    const badgeContrast = await page.locator(".o_equipment_state").evaluateAll((nodes) => {
        const luminance = (color) => {
            const rgb = color
                .match(/[0-9.]+/g)
                .slice(0, 3)
                .map(Number)
                .map((value) => {
                    const x = value / 255;
                    return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4);
                });
            return rgb[0] * 0.2126 + rgb[1] * 0.7152 + rgb[2] * 0.0722;
        };
        return nodes.map((node) => {
            const style = getComputedStyle(node);
            return {
                text: node.textContent.trim(),
                ratio: (luminance(style.backgroundColor) + 0.05) / (luminance(style.color) + 0.05),
            };
        });
    });
    assert(
        badgeContrast.every((badge) => badge.ratio >= 4.5),
        JSON.stringify(badgeContrast),
    );
    const fallback = page.locator(".o_equipment_card_image img").first();
    assert(await fallback.evaluate((img) => img.complete && img.naturalWidth > 0));
    await page.screenshot({
        path: path.join(evidence, "equipment-ar-desktop.png"),
        fullPage: true,
    });
    await page.setViewportSize({ width: 390, height: 844 });
    await noOverflow(page, "Equipment phone");
    await page.screenshot({ path: path.join(evidence, "equipment-ar-mobile.png"), fullPage: true });
    await page.goto(`${base}/odoo/action-${settings.equipment_action}/${settings.equipment_id}`);
    await page.locator(".o_equipment_identity").waitFor();
    await noOverflow(page, "Profile phone");
    await page.screenshot({
        path: path.join(evidence, "equipment-profile-ar-mobile.png"),
        fullPage: true,
    });
    // The app theme must not bleed into unrelated native Odoo screens.
    await page.setViewportSize({ width: 1440, height: 1080 });
    await page.goto(`${base}/odoo/action-${settings.contact_action}`);
    await page.locator(".o_control_panel").waitFor();
    await page.waitForFunction(
        () => !document.querySelector(".o_equipment_workspace, .o_equipment_dashboard"),
    );
    const background = await page
        .locator(".o_main_navbar")
        .evaluate((el) => getComputedStyle(el).backgroundColor);
    assert.notEqual(background, "rgb(17, 43, 64)");
    // A real operator in English/LTR must see the dashboard but no finance block.
    const staff = await browser.newContext({ viewport: { width: 1440, height: 1080 } });
    await login(staff, settings.operator_login, settings.operator_password);
    const ownId = await rpc(staff, "equipment.operation.dashboard", "create", [
        {
            date_from: new Date().toISOString().slice(0, 10),
            date_to: new Date().toISOString().slice(0, 10),
        },
    ]);
    const english = await staff.newPage();
    english.on("pageerror", (e) => errors.push(e.message));
    await english.goto(`${base}/odoo/action-${settings.dashboard_action}/${ownId}`);
    await english.locator(".o_equipment_overview").waitFor();
    assert.equal(await english.evaluate(() => getComputedStyle(document.body).direction), "ltr");
    assert(
        (await english.locator(".o_equipment_overview").innerText()).includes(
            "Equipment status distribution",
        ),
    );
    assert.equal(await english.locator(".o_equipment_finance").count(), 0);
    await noOverflow(english, "English desktop");
    await english.screenshot({
        path: path.join(evidence, "dashboard-en-operator.png"),
        fullPage: true,
    });
    await english.emulateMedia({ reducedMotion: "reduce" });
    assert.equal(
        await english
            .locator(".o_equipment_metric_navy")
            .evaluate((el) => getComputedStyle(el).transitionDuration),
        "0s",
    );
    // Keyboard activation uses the same source action as pointer activation.
    await english.locator(".o_equipment_metric_navy").focus();
    await english.keyboard.press("Enter");
    await english.locator(".o_list_renderer").waitFor();
    const operatorCount = await rpc(staff, "maintenance.equipment", "search_count", [
        [["operation_enabled", "=", true]],
    ]);
    assert.equal(await english.locator(".o_data_row").count(), operatorCount);
    // Missing operational evidence must render an empty state and undefined ratios.
    const emptyId = await rpc(staff, "equipment.operation.dashboard", "create", [
        { date_from: "2000-01-01", date_to: "2000-01-01" },
    ]);
    await english.goto(`${base}/odoo/action-${settings.dashboard_action}/${emptyId}`);
    await english.locator(".o_equipment_empty_hint").waitFor();
    assert.equal(
        (await english.locator(".o_equipment_hours_total strong").innerText()).trim(),
        "0.0",
    );
    assert.deepEqual(await english.locator(".o_equipment_ratio strong").allInnerTexts(), [
        "—",
        "—",
    ]);
    assert.deepEqual(errors, []);
    const result = {
        source: "Explicit DEMO fixtures, real approved logs and capacity records",
        arabicRTL: "PASS",
        englishLTR: "PASS",
        desktop: "1440x1080",
        tablet: "834x1194",
        phone: "390x844",
        responsiveOverflow: "NONE",
        liveCounters: "PASS",
        equipmentFilter: "PASS",
        sourceDrilldown: "PASS",
        galleryStates: "PASS",
        themeIsolation: "PASS",
        financeRoleIsolation: "PASS",
        criticalTextContrast: "WCAG AA",
        browserExceptions: 0,
        keyboardDrilldown: "PASS",
        reducedMotion: "PASS",
        emptyState: "PASS",
    };
    fs.writeFileSync(
        path.join(evidence, "visual-result.json"),
        JSON.stringify(result, null, 2) + "\n",
    );
    console.log(JSON.stringify(result));
    await browser.close();
})().catch(async (e) => {
    console.error(e.stack || e.message);
    if (browser) await browser.close();
    process.exitCode = 1;
});
