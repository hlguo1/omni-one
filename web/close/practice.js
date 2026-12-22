// These are also the rows shown in Guide. No real shop information is used.
window.OMNI_PRACTICE = [
  {
    name: "orders.csv",
    label: "Orders",
    line: "Two blue mugs · $30 in sales",
    csv: "date,order_id,product,quantity,sales,fees,shipping\r\n2026-10-01,X001,Blue Mug,2,30,0,3\r\n"
  },
  {
    name: "supplier_costs.csv",
    label: "Product costs",
    line: "Two mugs at $5 each · $10 total",
    csv: "product,unit_cost,supplier\r\nBlue Mug,5,Local Clay\r\n"
  },
  {
    name: "inventory.csv",
    label: "Inventory",
    line: "One blue mug left in stock",
    csv: "product,on_hand,supplier\r\nBlue Mug,1,Local Clay\r\n"
  }
];
