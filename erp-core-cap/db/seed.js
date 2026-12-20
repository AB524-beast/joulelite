const fs = require('fs');
const path = require('path');
const sqlite3 = require('sqlite3');
const crypto = require('crypto');
const { faker } = require('@faker-js/faker');

const dbPath = process.env.ERP_DB_PATH || path.join(__dirname, '..', 'erp.db');
const tenants = ['ACME_CORP', 'GLOBEX_IND'];
const categories = ['Electronics', 'Raw Metals', 'Packaging', 'Sensors'];
const regions = ['EMEA', 'APJ', 'NA', 'LATAM'];
const terms = ['NET30', 'NET45', 'NET60'];
const statuses = ['Open', 'Delivered', 'Delayed', 'Cancelled'];

const uuid = () => crypto.randomUUID();
const randInt = (min, max) => Math.floor(Math.random() * (max - min + 1)) + min;
const pick = (arr) => arr[randInt(0, arr.length - 1)];

function run(db, sql, params = []) {
  return new Promise((resolve, reject) => {
    db.run(sql, params, function (err) {
      if (err) reject(err);
      else resolve(this);
    });
  });
}

function get(db, sql, params = []) {
  return new Promise((resolve, reject) => {
    db.get(sql, params, (err, row) => {
      if (err) reject(err);
      else resolve(row);
    });
  });
}

async function main() {
  if (!fs.existsSync(dbPath)) {
    throw new Error(`Missing ${dbPath}. Run: npx cds deploy --to sqlite:erp.db first.`);
  }

  const db = new sqlite3.Database(dbPath);
  await run(db, 'PRAGMA journal_mode=WAL;');
  await run(db, 'PRAGMA busy_timeout=5000;');

  const existing = await get(db, 'SELECT COUNT(*) AS cnt FROM sap_erp_copilot_Deliveries');
  if (existing && existing.cnt >= 3000) {
    console.log(`Already seeded (${existing.cnt} deliveries). Skipping.`);
    db.close();
    return;
  }

  await run(db, 'BEGIN TRANSACTION;');
  try {
    const vendorsByTenant = {};
    const materialsByTenant = {};
    const ordersByTenant = {};

    for (const tenantCode of tenants) {
      vendorsByTenant[tenantCode] = [];
      materialsByTenant[tenantCode] = [];
      ordersByTenant[tenantCode] = [];

      // 60 Vendors per tenant (120 total)
      for (let i = 1; i <= 60; i++) {
        const id = uuid();
        const code = `V-${tenantCode.slice(0, 4)}-${String(i).padStart(3, '0')}`;
        vendorsByTenant[tenantCode].push(id);
        await run(
          db,
          `INSERT INTO sap_erp_copilot_Vendors
           (ID, tenantCode, vendorCode, name, country, rating, paymentTerm)
           VALUES (?, ?, ?, ?, ?, ?, ?)`,
          [
            id,
            tenantCode,
            code,
            faker.company.name(),
            faker.location.country(),
            Number((Math.random() * 2.5 + 2.5).toFixed(2)),
            pick(terms)
          ]
        );
      }

      // 140 Materials per tenant (280 total)
      for (let i = 1; i <= 140; i++) {
        const id = uuid();
        const code = `MAT-${String(i).padStart(4, '0')}`;
        const safety = randInt(20, 120);
        const stock = Math.random() < 0.25 ? randInt(0, safety - 1) : randInt(safety, safety * 4);
        materialsByTenant[tenantCode].push(id);
        await run(
          db,
          `INSERT INTO sap_erp_copilot_Materials
           (ID, tenantCode, materialCode, description, category, unitPrice, stockOnHand, safetyStock)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)`,
          [
            id,
            tenantCode,
            code,
            `${faker.commerce.productAdjective()} ${faker.commerce.productMaterial()} Unit`,
            pick(categories),
            Number((Math.random() * 900 + 15).toFixed(2)),
            stock,
            safety
          ]
        );
      }

      // 1,100 SalesOrders per tenant (2,200 total) + ~2,200 items
      for (let i = 1; i <= 1100; i++) {
        const orderId = uuid();
        const orderNum = `SO-${tenantCode.slice(0, 3)}-${20260000 + i}`;
        const dt = faker.date.between({ from: '2026-01-01', to: '2026-12-15' });
        const orderDate = dt.toISOString().slice(0, 10);
        const status = pick(statuses);
        const qty = randInt(1, 50);
        const unit = Number((Math.random() * 400 + 25).toFixed(2));
        const total = Number((qty * unit).toFixed(2));
        ordersByTenant[tenantCode].push(orderId);

        await run(
          db,
          `INSERT INTO sap_erp_copilot_SalesOrders
           (ID, tenantCode, orderNumber, customer, region, orderDate, status, totalAmount)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)`,
          [orderId, tenantCode, orderNum, faker.company.name(), pick(regions), orderDate, status, total]
        );

        await run(
          db,
          `INSERT INTO sap_erp_copilot_SalesOrderItems
           (ID, tenantCode, order_ID, material_ID, quantity, netValue)
           VALUES (?, ?, ?, ?, ?, ?)`,
          [uuid(), tenantCode, orderId, pick(materialsByTenant[tenantCode]), qty, total]
        );
      }

      // 1,600 Deliveries per tenant (3,200 total) -> 9,000+ total rows across tables
      for (let i = 1; i <= 1600; i++) {
        const exp = faker.date.between({ from: '2026-01-01', to: '2026-12-10' });
        const isLate = Math.random() < 0.35;
        const delayDays = isLate ? randInt(1, 21) : 0;
        const act = new Date(exp.getTime() + delayDays * 86400000);

        await run(
          db,
          `INSERT INTO sap_erp_copilot_Deliveries
           (ID, tenantCode, deliveryCode, vendor_ID, material_ID, expectedDate, actualDate, delayDays, quantity)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`,
          [
            uuid(),
            tenantCode,
            `DLV-${tenantCode.slice(0, 3)}-${String(i).padStart(5, '0')}`,
            pick(vendorsByTenant[tenantCode]),
            pick(materialsByTenant[tenantCode]),
            exp.toISOString().slice(0, 10),
            act.toISOString().slice(0, 10),
            delayDays,
            randInt(10, 400)
          ]
        );
      }
    }

    await run(db, 'COMMIT;');
    const dCount = await get(db, 'SELECT COUNT(*) AS cnt FROM sap_erp_copilot_Deliveries');
    const oCount = await get(db, 'SELECT COUNT(*) AS cnt FROM sap_erp_copilot_SalesOrders');
    console.log(`Seed complete: ${oCount.cnt} sales orders, ${dCount.cnt} deliveries.`);
  } catch (err) {
    await run(db, 'ROLLBACK;');
    throw err;
  } finally {
    db.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
