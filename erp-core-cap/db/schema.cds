namespace sap.erp.copilot;

entity Vendors {
  key ID          : UUID;
      tenantCode  : String(32);
      vendorCode  : String(16);
      name        : String(120);
      country     : String(60);
      rating      : Decimal(3,2);
      paymentTerm : String(20);
      deliveries  : Association to many Deliveries on deliveries.vendor = $self;
}

entity Materials {
  key ID           : UUID;
      tenantCode   : String(32);
      materialCode : String(20);
      description  : String(180);
      category     : String(60);
      unitPrice    : Decimal(10,2);
      stockOnHand  : Integer;
      safetyStock  : Integer;
}

entity SalesOrders {
  key ID          : UUID;
      tenantCode  : String(32);
      orderNumber : String(20);
      customer    : String(120);
      region      : String(30);
      orderDate   : Date;
      status      : String(20);
      totalAmount : Decimal(12,2);
      items       : Composition of many SalesOrderItems on items.order = $self;
}

entity SalesOrderItems {
  key ID         : UUID;
      tenantCode : String(32);
      order      : Association to SalesOrders;
      material   : Association to Materials;
      quantity   : Integer;
      netValue   : Decimal(12,2);
}

entity Deliveries {
  key ID           : UUID;
      tenantCode   : String(32);
      deliveryCode : String(20);
      vendor       : Association to Vendors;
      material     : Association to Materials;
      expectedDate : Date;
      actualDate   : Date;
      delayDays    : Integer;
      quantity     : Integer;
}
