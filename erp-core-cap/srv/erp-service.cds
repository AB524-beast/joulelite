using { sap.erp.copilot as db } from '../db/schema';

service ERPService @(path: '/odata/v4/erp') {
  @readonly entity Vendors as projection on db.Vendors;
  @readonly entity Materials as projection on db.Materials;
  @readonly entity SalesOrders as projection on db.SalesOrders;
  @readonly entity SalesOrderItems as projection on db.SalesOrderItems;
  @readonly entity Deliveries as projection on db.Deliveries;
}
