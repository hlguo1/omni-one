// Sample response from /api/v1/seller/close (seed 42). Temporary directory omitted.
window.OMNI_SAMPLE = {
  "date": "2026-12-17",
  "shop": "our shop",
  "locale": "en",
  "headline": "Profit $169.09 (61.7%) · $102.75 at risk in 3 angry messages · 1 reorder(s) TODAY · 0 leak(s) to plug",
  "kpis": {
    "gmv": 274.0,
    "fees": 16.71,
    "shipping": 24.0,
    "net": 233.29,
    "cogs": 64.2,
    "true_profit": 169.09,
    "margin_pct": 61.7,
    "orders": 8,
    "aov": 34.25,
    "fees_estimated": true,
    "fees_estimated_count": 5,
    "best_seller": {
      "product": "Tote Bag Handmade",
      "qty": 6,
      "gmv": 140.0
    },
    "money_at_risk_usd": 102.75
  },
  "do_today": [
    "Reply to 3 message(s) — $102.75 at risk (drafts below, cite file:line)",
    "Reorder Tote Bag Handmade x10 from Acme Textiles (2.3d left)",
    "No money leaks — push best seller"
  ],
  "reorder_sheet": [
    {
      "product": "Tote Bag Handmade",
      "on_hand": 2,
      "sold_7d": 6,
      "daily_velocity": 0.86,
      "days_left": 2.3,
      "reorder_qty": 10,
      "cover_days": 14,
      "supplier": "Acme Textiles",
      "urgency": "ORDER TODAY",
      "citation": "[inventory.csv:2] Tote Bag Handmade on_hand=2"
    }
  ],
  "reorder_plan": {
    "budget_constrained": false,
    "cash_budget_usd": null,
    "total_needed_usd": 40.0,
    "allocated_usd": 40.0,
    "unfunded_gap_usd": 0.0,
    "protected_profit_usd": 166.7,
    "blended_roi_multiple": 4.17,
    "lines": [
      {
        "product": "Tote Bag Handmade",
        "supplier": "Acme Textiles",
        "urgency": "ORDER TODAY",
        "days_left": 2.3,
        "on_hand": 2,
        "reorder_qty": 10,
        "safety_stock": 2,
        "unit_cogs": 4.0,
        "reorder_cost_usd": 40.0,
        "profit_per_unit": 16.67,
        "protected_profit_usd": 166.7,
        "daily_stockout_loss_usd": 14.34,
        "roi_per_dollar": 4.17,
        "priority_score": 6.255,
        "citation": "[inventory.csv:2] Tote Bag Handmade on_hand=2",
        "allocated_qty": 10,
        "allocated_cost_usd": 40.0,
        "funded_pct": 100.0
      }
    ],
    "deferred": []
  },
  "dead_stock_note": [],
  "reply_queue": [
    {
      "channel": "dm",
      "customer": "Alice",
      "summary": "Alice: Hi! My tote bag hasn't arrived yet, ordered 5 days ago. Worried.",
      "draft": "Hi Alice! I'm really sorry about your late delivery — I just pulled your order ([instagram_dm.txt:1] Alice: Hi! My tote bag hasn't arrived yet, ordered 5 days) and I'm checking tracking/supplier right now. I'll update you within 2 hours with a fix (reship/refund — your choice). Thank you for your patience with our shop!",
      "citation": "[instagram_dm.txt:1] Alice: Hi! My tote bag hasn't arrived yet, ordered 5 days",
      "priority": "P0-reply-in-2h"
    },
    {
      "channel": "dm",
      "customer": "Charlie",
      "summary": "Charlie: Where is my order? No tracking.",
      "draft": "Hi Charlie! I'm really sorry about your missing tracking — I just pulled your order ([instagram_dm.txt:4] Charlie: Where is my order? No tracking.) and I'm checking tracking/supplier right now. I'll update you within 2 hours with a fix (reship/refund — your choice). Thank you for your patience with our shop!",
      "citation": "[instagram_dm.txt:4] Charlie: Where is my order? No tracking.",
      "priority": "P0-reply-in-2h"
    },
    {
      "channel": "review",
      "customer": "customer",
      "summary": "2024-09-11 Ceramic Mug 2 Arrived chipped, very disappointed",
      "draft": "Thank you for flagging this ([reviews.csv:3] 2024-09-11 Ceramic Mug 2 Arrived chipped, very disappointed) — we're sorry about your customer experience. We've fixed the packing/quality check that caused it. Please DM us for a free replacement or refund — we want to make this right. — our shop",
      "citation": "[reviews.csv:3] 2024-09-11 Ceramic Mug 2 Arrived chipped, very disappointed",
      "priority": "P0-reply-in-2h"
    }
  ],
  "money_leaks": [],
  "listing_fixes": [
    {
      "fix": "REVIEW_CRISIS",
      "title": "Bad review — fix + public reply: 2024-09-11 Ceramic Mug 2 Arrived chipped, very disappointed",
      "evidence": "[reviews.csv:3] 2024-09-11 Ceramic Mug 2 Arrived chipped, very disappointed"
    },
    {
      "fix": "PRICE_MISMATCH",
      "title": "Price mismatch: Tote Bag Handmade {'etsy': 14.0, 'shopify': 28.0} (100% diff) — align to avoid complaints",
      "evidence": "[orders] Tote Bag Handmade {'etsy': 14.0, 'shopify': 28.0}"
    },
    {
      "fix": "PRICE_MISMATCH",
      "title": "Price mismatch: Ceramic Mug {'etsy': 11.0, 'shopify': 22.0} (100% diff) — align to avoid complaints",
      "evidence": "[orders] Ceramic Mug {'etsy': 11.0, 'shopify': 22.0}"
    }
  ],
  "po_draft": "Subject: Reorder request — Acme Textiles\n\nHi Acme Textiles!\n\nPlease send the following for our shop:\n  - Tote Bag Handmade: 10 units (have 2, 2.3d left) [[inventory.csv:2] Tote Bag Handmade on_hand=2]\n\nPlease confirm price + ETA. Last invoice numbers are cited above from our records.\n\nThanks!\nour shop",
  "sku_pnl": [
    {
      "sku_norm": "tote bag handmade",
      "product": "Tote Bag Handmade",
      "units_sold": 6,
      "orders_count": 4,
      "gmv": 140.0,
      "fees": 7.98,
      "shipping": 8.0,
      "unit_cogs": 4.0,
      "cogs": 24.0,
      "cogs_source": "invoice_today",
      "cogs_match_type": "fuzzy",
      "cogs_fuzzy_matched": true,
      "cogs_unmatched": false,
      "cogs_warning": "Fuzzy cost match: 'Tote Bag Handmade' -> 'Tote Bag Canvas' ($4.00)",
      "cogs_citation": "[supplier_invoice_2024-09-10.txt:2] Tote Bag Canvas 50 x 4.00 200.00",
      "true_profit": 100.02,
      "margin_pct": 71.4,
      "profit_per_unit": 16.67,
      "avg_price": 23.33,
      "on_hand": 2,
      "daily_velocity": 0.86,
      "velocity_std": 0.0,
      "days_left": 2.3,
      "working_capital_tied_usd": 8.0,
      "gmroi": 651.92,
      "supplier": "Acme Textiles",
      "quadrant": "STOCKOUT_EMERGENCY",
      "channels": {
        "etsy": {
          "units": 2,
          "gmv": 28.0,
          "fees": 3.84
        },
        "shopify": {
          "units": 4,
          "gmv": 112.0,
          "fees": 4.14
        }
      },
      "citation": "[etsy_settlement.csv:3] Tote Bag Handmade qty2 gmv$28.0 fees$3.84 net$24.16"
    },
    {
      "sku_norm": "print botanical",
      "product": "Print - Botanical",
      "units_sold": 3,
      "orders_count": 1,
      "gmv": 45.0,
      "fees": 1.61,
      "shipping": 5.0,
      "unit_cogs": 4.5,
      "cogs": 13.5,
      "cogs_source": "heuristic_30pct",
      "cogs_match_type": "unmatched",
      "cogs_fuzzy_matched": false,
      "cogs_unmatched": true,
      "cogs_warning": "No supplier catalog match; using 30% heuristic COGS",
      "cogs_citation": "[cogs:30pct_heuristic]",
      "true_profit": 24.89,
      "margin_pct": 55.3,
      "profit_per_unit": 8.3,
      "avg_price": 15.0,
      "on_hand": 40,
      "daily_velocity": 0.43,
      "velocity_std": 0.0,
      "days_left": 93.2,
      "working_capital_tied_usd": 180.0,
      "gmroi": 7.21,
      "supplier": "Paper Co",
      "quadrant": "STAR",
      "channels": {
        "shopify": {
          "units": 3,
          "gmv": 45.0,
          "fees": 1.61
        }
      },
      "citation": "[shopify_orders.csv:5] Print - Botanical qty3 gmv$45.0 fees$1.61 net$38.39"
    },
    {
      "sku_norm": "knitted scarf",
      "product": "Knitted Scarf",
      "units_sold": 1,
      "orders_count": 1,
      "gmv": 45.0,
      "fees": 3.12,
      "shipping": 4.5,
      "unit_cogs": 13.5,
      "cogs": 13.5,
      "cogs_source": "heuristic_30pct",
      "cogs_match_type": "unmatched",
      "cogs_fuzzy_matched": false,
      "cogs_unmatched": true,
      "cogs_warning": "No supplier catalog match; using 30% heuristic COGS",
      "cogs_citation": "[cogs:30pct_heuristic]",
      "true_profit": 23.88,
      "margin_pct": 53.1,
      "profit_per_unit": 23.88,
      "avg_price": 45.0,
      "on_hand": 8,
      "daily_velocity": 0.14,
      "velocity_std": 0.0,
      "days_left": 55.9,
      "working_capital_tied_usd": 108.0,
      "gmroi": 11.53,
      "supplier": "Wool Co",
      "quadrant": "HEALTHY",
      "channels": {
        "etsy": {
          "units": 1,
          "gmv": 45.0,
          "fees": 3.12
        }
      },
      "citation": "[etsy_settlement.csv:2] Knitted Scarf qty1 gmv$45.0 fees$3.12 net$37.38"
    },
    {
      "sku_norm": "ceramic mug",
      "product": "Ceramic Mug",
      "units_sold": 3,
      "orders_count": 2,
      "gmv": 44.0,
      "fees": 4.0,
      "shipping": 6.5,
      "unit_cogs": 4.4,
      "cogs": 13.2,
      "cogs_source": "heuristic_30pct",
      "cogs_match_type": "unmatched",
      "cogs_fuzzy_matched": false,
      "cogs_unmatched": true,
      "cogs_warning": "No supplier catalog match; using 30% heuristic COGS",
      "cogs_citation": "[cogs:30pct_heuristic]",
      "true_profit": 20.3,
      "margin_pct": 46.1,
      "profit_per_unit": 6.77,
      "avg_price": 14.67,
      "on_hand": 15,
      "daily_velocity": 0.43,
      "velocity_std": 0.0,
      "days_left": 35.0,
      "working_capital_tied_usd": 66.02,
      "gmroi": 16.03,
      "supplier": "Clay Co",
      "quadrant": "STAR",
      "channels": {
        "etsy": {
          "units": 2,
          "gmv": 22.0,
          "fees": 3.06
        },
        "shopify": {
          "units": 1,
          "gmv": 22.0,
          "fees": 0.94
        }
      },
      "citation": "[etsy_settlement.csv:4] Ceramic Mug qty2 gmv$22.0 fees$3.06 net$15.94"
    }
  ],
  "sku_summary": {
    "sku_count": 4,
    "star_count": 3,
    "bleeder_count": 0,
    "dead_stock_count": 0,
    "working_capital_tied_usd": 362.02,
    "cogs_sources": {
      "heuristic_30pct": 3,
      "invoice_today": 1
    },
    "cogs_fuzzy_count": 1,
    "cogs_unmatched_count": 3,
    "cogs_warnings": [
      {
        "product": "Tote Bag Handmade",
        "match_type": "fuzzy",
        "warning": "Fuzzy cost match: 'Tote Bag Handmade' -> 'Tote Bag Canvas' ($4.00)",
        "citation": "[etsy_settlement.csv:3] Tote Bag Handmade qty2 gmv$28.0 fees$3.84 net$24.16"
      },
      {
        "product": "Print - Botanical",
        "match_type": "unmatched",
        "warning": "No supplier catalog match; using 30% heuristic COGS",
        "citation": "[shopify_orders.csv:5] Print - Botanical qty3 gmv$45.0 fees$1.61 net$38.39"
      },
      {
        "product": "Knitted Scarf",
        "match_type": "unmatched",
        "warning": "No supplier catalog match; using 30% heuristic COGS",
        "citation": "[etsy_settlement.csv:2] Knitted Scarf qty1 gmv$45.0 fees$3.12 net$37.38"
      },
      {
        "product": "Ceramic Mug",
        "match_type": "unmatched",
        "warning": "No supplier catalog match; using 30% heuristic COGS",
        "citation": "[etsy_settlement.csv:4] Ceramic Mug qty2 gmv$22.0 fees$3.06 net$15.94"
      }
    ],
    "cost_drifts": []
  },
  "payout_reconciliation": null,
  "health_score": {
    "score": 74,
    "grade": "B",
    "pillars": {
      "margin_health": 30.0,
      "inventory_health": 16.0,
      "customer_risk_health": 3.5,
      "leak_hygiene": 15.0,
      "integrity": 10.0
    },
    "max_score": 100
  },
  "citations": "every number cites [file:line]; cryptographically verifiable via VCP proof.json",
  "free": true,
  "offline": true,
  "profit_playbooks": {
    "total_recoverable_period_usd": 201.56,
    "total_recoverable_annual_usd": 10485.3,
    "top_play": {
      "play_id": "PREVENT_STOCKOUT_TOTE BAG HAN",
      "title": "Order Tote Bag Handmade x10 today — protects $100.35/wk gross profit",
      "period_upside_usd": 100.35,
      "annualized_upside_usd": 5218.2,
      "effort": "2 min (send po.txt)",
      "lever": "stockout_prevention",
      "evidence": "[inventory.csv:2] Tote Bag Handmade on_hand=2"
    },
    "plays": [
      {
        "play_id": "PREVENT_STOCKOUT_TOTE BAG HAN",
        "title": "Order Tote Bag Handmade x10 today — protects $100.35/wk gross profit",
        "period_upside_usd": 100.35,
        "annualized_upside_usd": 5218.2,
        "effort": "2 min (send po.txt)",
        "lever": "stockout_prevention",
        "evidence": "[inventory.csv:2] Tote Bag Handmade on_hand=2"
      },
      {
        "play_id": "RESCUE_COMPLAINTS_2H",
        "title": "Answer 3 angry customer(s) inside 2h (70% refund-save benchmark)",
        "period_upside_usd": 71.92,
        "annualized_upside_usd": 3739.84,
        "effort": "5 min",
        "lever": "reply_rescue",
        "evidence": "[instagram_dm.txt:1] Alice: Hi! My tote bag hasn't arrived yet, ordered 5 days"
      },
      {
        "play_id": "SHIPPING_THRESHOLD",
        "title": "Set $43 free-shipping threshold to recover 50% postage bleed → +$12.00/period",
        "period_upside_usd": 12.0,
        "annualized_upside_usd": 625.71,
        "effort": "5 min setting",
        "lever": "shipping_recovery_pct",
        "evidence": "[orders] shipping vs GMV"
      },
      {
        "play_id": "PRICE_OPTIMIZATION_5PCT",
        "title": "Test +5% price lift (conservative -0.5 elasticity) → +$8.32/period (+1.5 pts margin)",
        "period_upside_usd": 8.32,
        "annualized_upside_usd": 433.83,
        "effort": "15 min",
        "lever": "price_change_pct",
        "evidence": "[etsy_settlement.csv:3] Tote Bag Handmade qty2 gmv$28.0 fees$3.84 net$24.16"
      },
      {
        "play_id": "SUPPLIER_COGS_10PCT",
        "title": "Negotiate -10% bulk COGS discount on next PO → +$6.42/period",
        "period_upside_usd": 6.42,
        "annualized_upside_usd": 334.76,
        "effort": "1 email",
        "lever": "cogs_reduction_pct",
        "evidence": "[supplier_invoice_2024-09-10.txt:2] Tote Bag Canvas 50 x 4.00 200.00"
      },
      {
        "play_id": "CHANNEL_SHIFT_DIRECT",
        "title": "Include repeat-buyer QR card to shift 40% marketplace volume direct → save $2.55/period in fees",
        "period_upside_usd": 2.55,
        "annualized_upside_usd": 132.96,
        "effort": "insert card",
        "lever": "channel_shift_to_direct_pct",
        "evidence": "[orders] marketplace fee delta vs Shopify 2.9%+$0.30"
      }
    ]
  },
  "proof": {
    "vcp_version": "vcp-1.0",
    "algorithm": "SHA-256-Merkle-RFC6962",
    "inputs_root": "f182ec1c6402e92bbbdf6c7891588d2c7d1a1c958af154e951c121d2a1f394f7",
    "evidence_root": "17a06db4ea1faa22e33709287604718156f37bd97f13803c771ecf1fbb9f4eb2",
    "close_digest": "33e026c73aa706d02dc1e07e2f883679c36131a9d3e9b9c98e9bbb3e85d8ee68",
    "chain_prev": "GENESIS",
    "chain_hash": "b73e14fd61da218313d49d7ee69144ec3a3c6c1300b06403ad309650469e9a22",
    "input_files_count": 8,
    "claim_count": 44,
    "deterministic": true,
    "llm_arithmetic": false,
    "events_total": 23,
    "events_sealed": 23,
    "events_truncated": 0,
    "fees_estimated": true,
    "payout_reconciliation_status": "NONE"
  },
  "ingest_report": {
    "files_seen": 8,
    "files_ingested": 7,
    "by_source": {
      "orders": 8,
      "dm": 4,
      "inventory": 4,
      "review": 3,
      "supplier": 4
    },
    "errors": [],
    "skipped_duplicates": 1,
    "channels_detected": [
      "etsy",
      "shopify"
    ],
    "events": 23
  },
  "full_proof": {
    "vcp_version": "vcp-1.0",
    "algorithm": "SHA-256-Merkle-RFC6962",
    "shop": "our shop",
    "date": "2026-12-17",
    "inputs_root": "f182ec1c6402e92bbbdf6c7891588d2c7d1a1c958af154e951c121d2a1f394f7",
    "evidence_root": "17a06db4ea1faa22e33709287604718156f37bd97f13803c771ecf1fbb9f4eb2",
    "close_digest": "33e026c73aa706d02dc1e07e2f883679c36131a9d3e9b9c98e9bbb3e85d8ee68",
    "chain_prev": "GENESIS",
    "chain_hash": "b73e14fd61da218313d49d7ee69144ec3a3c6c1300b06403ad309650469e9a22",
    "input_files_count": 8,
    "claim_count": 44,
    "events_total": 23,
    "events_sealed": 23,
    "events_truncated": 0,
    "fees_estimated": true,
    "payout_reconciliation_status": "NONE",
    "input_manifest": [
      {
        "path": "etsy_settlement.csv",
        "bytes": 223,
        "sha256": "8d0d0f055dc6a985dd3a5159b1cdb825a387338e284c112245219d4aefcd950d",
        "lines": 4
      },
      {
        "path": "instagram_dm.txt",
        "bytes": 205,
        "sha256": "c33d4f4686bfb5f9dfb6bc1f9b04ee612901643dbd7e0994a4f656ee0d61673f",
        "lines": 4
      },
      {
        "path": "inventory.csv",
        "bytes": 162,
        "sha256": "3e08d7f6aaeb1447ffced6d45f86f216bc30b2cf39de3162fccacefe54bcf80b",
        "lines": 5
      },
      {
        "path": "reviews.csv",
        "bytes": 187,
        "sha256": "a7a390e3d55617046c3b1868c1c64e6f1d55f66f4ac410a5c0129551f71f8c41",
        "lines": 4
      },
      {
        "path": "shopify_orders.csv",
        "bytes": 397,
        "sha256": "1cad606401e4771f703eeda8fabe80d8de954dd442f3613e1fa55044db944cc2",
        "lines": 6
      },
      {
        "path": "supplier_invoice_2024-09-10.jpg",
        "bytes": 3,
        "sha256": "6e568e1f67fba258184c78181539e5e8fdee447e49bb706fc0ea34fbf12336a5",
        "lines": 0
      },
      {
        "path": "supplier_invoice_2024-09-10.jpg.txt",
        "bytes": 61,
        "sha256": "46c35e00d661de29e22e6697dd52a0c6575677d457ed0b0bfc0dc28655ae17ba",
        "lines": 3
      },
      {
        "path": "supplier_invoice_2024-09-10.txt",
        "bytes": 76,
        "sha256": "641de67f1aa570098d7bcde9d781451e9b27368d13c33b0e340a1986372b9289",
        "lines": 4
      }
    ],
    "claims": [
      {
        "claim_id": "kpi:aov",
        "kind": "kpi",
        "metric": "aov",
        "value": 34.25,
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "kpi:best_seller",
        "kind": "kpi",
        "metric": "best_seller",
        "value": {
          "product": "Tote Bag Handmade",
          "qty": 6,
          "gmv": 140.0
        },
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "kpi:cogs",
        "kind": "kpi",
        "metric": "cogs",
        "value": 64.2,
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "kpi:fees",
        "kind": "kpi",
        "metric": "fees",
        "value": 16.71,
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "kpi:fees_estimated",
        "kind": "kpi",
        "metric": "fees_estimated",
        "value": true,
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "kpi:fees_estimated_count",
        "kind": "kpi",
        "metric": "fees_estimated_count",
        "value": 5,
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "kpi:gmv",
        "kind": "kpi",
        "metric": "gmv",
        "value": 274.0,
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "kpi:margin_pct",
        "kind": "kpi",
        "metric": "margin_pct",
        "value": 61.7,
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "kpi:money_at_risk_usd",
        "kind": "kpi",
        "metric": "money_at_risk_usd",
        "value": 102.75,
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "kpi:net",
        "kind": "kpi",
        "metric": "net",
        "value": 233.29,
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "kpi:orders",
        "kind": "kpi",
        "metric": "orders",
        "value": 8,
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "kpi:shipping",
        "kind": "kpi",
        "metric": "shipping",
        "value": 24.0,
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "kpi:true_profit",
        "kind": "kpi",
        "metric": "true_profit",
        "value": 169.09,
        "citation": "[close:kpis]",
        "source_file": "",
        "line": null
      },
      {
        "claim_id": "reorder:0",
        "kind": "reorder",
        "metric": "Tote Bag Handmade",
        "value": {
          "on_hand": 2,
          "sold_7d": 6,
          "days_left": 2.3,
          "reorder_qty": 10,
          "urgency": "ORDER TODAY"
        },
        "citation": "[inventory.csv:2] Tote Bag Handmade on_hand=2",
        "source_file": "inventory.csv",
        "line": 2
      },
      {
        "claim_id": "reply:0",
        "kind": "reply",
        "metric": "dm",
        "value": {
          "priority": "P0-reply-in-2h",
          "customer": "Alice"
        },
        "citation": "[instagram_dm.txt:1] Alice: Hi! My tote bag hasn't arrived yet, ordered 5 days",
        "source_file": "instagram_dm.txt",
        "line": 1
      },
      {
        "claim_id": "reply:1",
        "kind": "reply",
        "metric": "dm",
        "value": {
          "priority": "P0-reply-in-2h",
          "customer": "Charlie"
        },
        "citation": "[instagram_dm.txt:4] Charlie: Where is my order? No tracking.",
        "source_file": "instagram_dm.txt",
        "line": 4
      },
      {
        "claim_id": "reply:2",
        "kind": "reply",
        "metric": "review",
        "value": {
          "priority": "P0-reply-in-2h",
          "customer": "customer"
        },
        "citation": "[reviews.csv:3] 2024-09-11 Ceramic Mug 2 Arrived chipped, very disappointed",
        "source_file": "reviews.csv",
        "line": 3
      },
      {
        "claim_id": "sku:0:tote bag handmade",
        "kind": "sku_pnl",
        "metric": "Tote Bag Handmade",
        "value": {
          "units_sold": 6,
          "gmv": 140.0,
          "cogs": 24.0,
          "true_profit": 100.02,
          "margin_pct": 71.4,
          "quadrant": "STOCKOUT_EMERGENCY"
        },
        "citation": "[etsy_settlement.csv:3] Tote Bag Handmade qty2 gmv$28.0 fees$3.84 net$24.16",
        "source_file": "etsy_settlement.csv",
        "line": 3
      },
      {
        "claim_id": "sku:1:print botanical",
        "kind": "sku_pnl",
        "metric": "Print - Botanical",
        "value": {
          "units_sold": 3,
          "gmv": 45.0,
          "cogs": 13.5,
          "true_profit": 24.89,
          "margin_pct": 55.3,
          "quadrant": "STAR"
        },
        "citation": "[shopify_orders.csv:5] Print - Botanical qty3 gmv$45.0 fees$1.61 net$38.39",
        "source_file": "shopify_orders.csv",
        "line": 5
      },
      {
        "claim_id": "sku:2:knitted scarf",
        "kind": "sku_pnl",
        "metric": "Knitted Scarf",
        "value": {
          "units_sold": 1,
          "gmv": 45.0,
          "cogs": 13.5,
          "true_profit": 23.88,
          "margin_pct": 53.1,
          "quadrant": "HEALTHY"
        },
        "citation": "[etsy_settlement.csv:2] Knitted Scarf qty1 gmv$45.0 fees$3.12 net$37.38",
        "source_file": "etsy_settlement.csv",
        "line": 2
      },
      {
        "claim_id": "sku:3:ceramic mug",
        "kind": "sku_pnl",
        "metric": "Ceramic Mug",
        "value": {
          "units_sold": 3,
          "gmv": 44.0,
          "cogs": 13.2,
          "true_profit": 20.3,
          "margin_pct": 46.1,
          "quadrant": "STAR"
        },
        "citation": "[etsy_settlement.csv:4] Ceramic Mug qty2 gmv$22.0 fees$3.06 net$15.94",
        "source_file": "etsy_settlement.csv",
        "line": 4
      },
      {
        "claim_id": "event:0",
        "kind": "event:orders",
        "metric": "order_gmv",
        "value": 45.0,
        "citation": "[etsy_settlement.csv:2] Knitted Scarf qty1 gmv$45.0 fees$3.12 net$37.38",
        "source_file": "etsy_settlement.csv",
        "line": 2
      },
      {
        "claim_id": "event:1",
        "kind": "event:orders",
        "metric": "order_gmv",
        "value": 28.0,
        "citation": "[etsy_settlement.csv:3] Tote Bag Handmade qty2 gmv$28.0 fees$3.84 net$24.16",
        "source_file": "etsy_settlement.csv",
        "line": 3
      },
      {
        "claim_id": "event:2",
        "kind": "event:orders",
        "metric": "order_gmv",
        "value": 22.0,
        "citation": "[etsy_settlement.csv:4] Ceramic Mug qty2 gmv$22.0 fees$3.06 net$15.94",
        "source_file": "etsy_settlement.csv",
        "line": 4
      },
      {
        "claim_id": "event:3",
        "kind": "event:dm",
        "metric": "dm",
        "value": "Alice: Hi! My tote bag hasn't arrived yet, ordered 5 days ago. Worried.",
        "citation": "[instagram_dm.txt:1] Alice: Hi! My tote bag hasn't arrived yet, ordered 5 days",
        "source_file": "instagram_dm.txt",
        "line": 1
      },
      {
        "claim_id": "event:4",
        "kind": "event:dm",
        "metric": "dm",
        "value": "Shop: Hi Alice, checking tracking — will update in 1h",
        "citation": "[instagram_dm.txt:2] Shop: Hi Alice, checking tracking — will update in 1h",
        "source_file": "instagram_dm.txt",
        "line": 2
      },
      {
        "claim_id": "event:5",
        "kind": "event:dm",
        "metric": "dm",
        "value": "Bob: Amazing mug! Will order again.",
        "citation": "[instagram_dm.txt:3] Bob: Amazing mug! Will order again.",
        "source_file": "instagram_dm.txt",
        "line": 3
      },
      {
        "claim_id": "event:6",
        "kind": "event:dm",
        "metric": "dm",
        "value": "Charlie: Where is my order? No tracking.",
        "citation": "[instagram_dm.txt:4] Charlie: Where is my order? No tracking.",
        "source_file": "instagram_dm.txt",
        "line": 4
      },
      {
        "claim_id": "event:7",
        "kind": "event:inventory",
        "metric": "on_hand",
        "value": 2.0,
        "citation": "[inventory.csv:2] Tote Bag Handmade on_hand=2",
        "source_file": "inventory.csv",
        "line": 2
      },
      {
        "claim_id": "event:8",
        "kind": "event:inventory",
        "metric": "on_hand",
        "value": 15.0,
        "citation": "[inventory.csv:3] Ceramic Mug on_hand=15",
        "source_file": "inventory.csv",
        "line": 3
      },
      {
        "claim_id": "event:9",
        "kind": "event:inventory",
        "metric": "on_hand",
        "value": 40.0,
        "citation": "[inventory.csv:4] Print - Botanical on_hand=40",
        "source_file": "inventory.csv",
        "line": 4
      },
      {
        "claim_id": "event:10",
        "kind": "event:inventory",
        "metric": "on_hand",
        "value": 8.0,
        "citation": "[inventory.csv:5] Knitted Scarf on_hand=8",
        "source_file": "inventory.csv",
        "line": 5
      },
      {
        "claim_id": "event:11",
        "kind": "event:review",
        "metric": "review",
        "value": "2024-09-11 Tote Bag Handmade 5 Love it! Perfect size",
        "citation": "[reviews.csv:2] 2024-09-11 Tote Bag Handmade 5 Love it! Perfect size",
        "source_file": "reviews.csv",
        "line": 2
      },
      {
        "claim_id": "event:12",
        "kind": "event:review",
        "metric": "review",
        "value": "2024-09-11 Ceramic Mug 2 Arrived chipped, very disappointed",
        "citation": "[reviews.csv:3] 2024-09-11 Ceramic Mug 2 Arrived chipped, very disappointed",
        "source_file": "reviews.csv",
        "line": 3
      },
      {
        "claim_id": "event:13",
        "kind": "event:review",
        "metric": "review",
        "value": "2024-09-12 Print - Botanical 5 Beautiful!",
        "citation": "[reviews.csv:4] 2024-09-12 Print - Botanical 5 Beautiful!",
        "source_file": "reviews.csv",
        "line": 4
      },
      {
        "claim_id": "event:14",
        "kind": "event:orders",
        "metric": "order_gmv",
        "value": 56.0,
        "citation": "[shopify_orders.csv:2] Tote Bag Handmade qty2 gmv$56.0 fees$1.92 net$50.08",
        "source_file": "shopify_orders.csv",
        "line": 2
      },
      {
        "claim_id": "event:15",
        "kind": "event:orders",
        "metric": "order_gmv",
        "value": 22.0,
        "citation": "[shopify_orders.csv:3] Ceramic Mug qty1 gmv$22.0 fees$0.94 net$17.56",
        "source_file": "shopify_orders.csv",
        "line": 3
      },
      {
        "claim_id": "event:16",
        "kind": "event:orders",
        "metric": "order_gmv",
        "value": 28.0,
        "citation": "[shopify_orders.csv:4] Tote Bag Handmade qty1 gmv$28.0 fees$1.11 net$26.89",
        "source_file": "shopify_orders.csv",
        "line": 4
      },
      {
        "claim_id": "event:17",
        "kind": "event:orders",
        "metric": "order_gmv",
        "value": 45.0,
        "citation": "[shopify_orders.csv:5] Print - Botanical qty3 gmv$45.0 fees$1.61 net$38.39",
        "source_file": "shopify_orders.csv",
        "line": 5
      },
      {
        "claim_id": "event:18",
        "kind": "event:orders",
        "metric": "order_gmv",
        "value": 28.0,
        "citation": "[shopify_orders.csv:6] Tote Bag Handmade qty1 gmv$28.0 fees$1.11 net$22.89",
        "source_file": "shopify_orders.csv",
        "line": 6
      },
      {
        "claim_id": "event:19",
        "kind": "event:supplier",
        "metric": "cogs",
        "value": 200.0,
        "citation": "[supplier_invoice_2024-09-10.jpg.txt:2] Tote Bag Canvas 50 x 4.00 200.00",
        "source_file": "supplier_invoice_2024-09-10.jpg.txt",
        "line": 2
      },
      {
        "claim_id": "event:20",
        "kind": "event:supplier",
        "metric": "cogs_total",
        "value": 215.0,
        "citation": "[supplier_invoice_2024-09-10.jpg.txt:3] Total $215.00",
        "source_file": "supplier_invoice_2024-09-10.jpg.txt",
        "line": 3
      },
      {
        "claim_id": "event:21",
        "kind": "event:supplier",
        "metric": "cogs",
        "value": 200.0,
        "citation": "[supplier_invoice_2024-09-10.txt:2] Tote Bag Canvas 50 x 4.00 200.00",
        "source_file": "supplier_invoice_2024-09-10.txt",
        "line": 2
      },
      {
        "claim_id": "event:22",
        "kind": "event:supplier",
        "metric": "cogs_total",
        "value": 215.0,
        "citation": "[supplier_invoice_2024-09-10.txt:4] Total $215.00",
        "source_file": "supplier_invoice_2024-09-10.txt",
        "line": 4
      }
    ],
    "leaf_hashes": [
      "9b39cded306a32ab2cd5056f03784e0ea5449ef8e68e6d0df89ac60b4846ac46",
      "78303b74b51ec8c6aeb3453f4662ad44f4b37bdc07aa0eecd42156ef13cff6d3",
      "39bc79b90e73687f84936eb637695c420c54ae042c8c6d8864a29dbecf117dff",
      "7d9ec137a4afb714d6b09d4fc1f2daa5423f189defc6c0064c2c7a9d20b2debc",
      "5cf8f2e2e27a69f91d43f5c339643585e29e7c992c32f571a864eda25e25f1a0",
      "0650446133e2441bedb420a27a899dd6f8a104d67ab7ab1d56f6e6a270ff8220",
      "bacf6ef5786fd9a073d885940f76610d7bb50fbb3f9918adcef3d87b1c166516",
      "0b6b5c61b72c37938caf2aa965513ffd2ba044ffebee84b2e02e5b961b498b35",
      "c32bf5b979215c77537a7ab3df6916c57bc2126cfbf93145d9e68d55bade4a2c",
      "6f70bcd04e1de1a21d2f9764a6f0179fbcd10548d801e359d9e5617f1aa0cf09",
      "ddf40809ea60ee8f3cd25b3c3ff9f1e84e128669454edd1c81a35b8e4dc71ed8",
      "756fb78043803984ed0912ce775b11176de61a028fa7f8cdb1786a446d191cd5",
      "32d9823516903b3109cef33ca9b304bc5e64be641dd1824b4329f31a12cbca1c",
      "8ee2f5fca487bbee6ac7aa733ef4af82db1d335fd690056357d70cbcac0e59cb",
      "ada469863f736639f3b5683ec301e404c53d1519e24dffe0507f367d3c0f52ec",
      "0c8fac98719d9189b9dfd4f0bcb07582a207ba357963830254694a76b1778240",
      "fd374cc3e2550635f4989f9b38cc1fea8ef891ce4edcb6be8b0fe8b0ee438660",
      "47c2aa34d9b65fead8611b82dff945efec89224bfde8b82efcaecd7837162e73",
      "3bbbc4d95bb6b9a4f94bc865e20a75de1951f5f4e3fc09a68733850ffd3ce849",
      "3720a4365a73f592028c507f4a01c9715836982c0e26f27835e4c4a7893165c6",
      "07bf61ee1931b406b497ac6dc6bf2ed21b202a79e5d51b80192d0ffd74615883",
      "678849c2df774c05597625935f9123de90143c9bdec2750d212b9de18200e715",
      "6a11fd717399d3090aa017872671befc1d221edcf66262aae94a3d5cfd37c5be",
      "d02edc13d9ac49cfa061194b2624d7ac36e0fc374594701901b99a1724ea718c",
      "d8d6a0f2340235f124ed5ba10e9ddb5e05cea9243c8368dfdf8427159f7f667e",
      "d5a60bc02f687863a020dbbb9def4998e7ea0d69fd3d9db520614dd201923a7c",
      "5e89282f5b6e578e3813dee3e4e546e3ea90208b20aa7b3615e40afc15e5bd53",
      "3217028c470e631bafe12c7ceffc823e7539781b95d42e0a99fab941d114b510",
      "777ca11faae05568ba0fbc964916f398a33a700410d58a21cfc899116def447a",
      "32c51b2dbd587b0ef3d66d7a3ea7433be7fdc82cd799e21af321b870a8020889",
      "91d6c6a6a9a8675a7727003019c3dbf457924669c9a2c151ac9193856bb9dfb0",
      "17006a5d5ccb8656cb54382f2d2b8d33d31cc339af2b521d6e44aeb5ecf6d72b",
      "5228851c711096585e532797f8218150a86aeaf8ec28bf8ee71b9f1e8109fdbe",
      "6de4e8e558b320779522080451cd7af7cb3bd54813a1705685486adf51d55b81",
      "67842186ec2894c0edc2f5bda1e6c93bebc70d3f0d32379008f32ecbcff32d62",
      "9ecb88edc976d50ef964296538e8f162965db21ccb21ba5ce090df360f02c737",
      "0179dbd0133c75e15fb1cab2c3c31db3abf79bac448bbdddc5f5c5ae99a62aa9",
      "3a0412d9a1836374b56f4f9477d2365401a9a48778c67f18e3879ead49abc370",
      "1eedd7652b578fc71b181b9167cb0e3eb65920e7e17596a9b579a479469fa7ee",
      "43ffdb74ca64bdb555081d48155915bdfb67f57171ec4e8c9d4911a5f5b61f9b",
      "a245ecb3de48de3ff5c2681a7600de4a77f62ab08064838809b8bbeb6df11dd6",
      "b72804c5c4d5f628bc3f79bbe854a1d5b3067b3bf35b7b2645020860db7ddbaf",
      "327624d0c1faae956ef4d3e98b8b3b9bf5f24c6eda45fbad1f0b45f812f22237",
      "4c8b71dd183f85902f2351dd77395ee00f52d61f1be82e3c3f81532e94b7d229"
    ],
    "deterministic": true,
    "llm_arithmetic": false
  }
};
