# 04 — Daily Habits: Auto-Watch, Done-List & 30-Day Streaks

> **Day 1 saves one refund (paying for the tool forever — it's $0).**
> **Day 7 locks in your supplier cost catalog and EWMA demand velocity.**
> **Day 30 turns your shop into a calm `money_at_risk -> $0` streak with an unbroken cryptographic ledger.**

---

## The Compounding 30-Day Habit Loop

```mermaid
flowchart LR
    D1["Day 1: Drop Exports + Invoice Photo"] --> W["omni-one watch (Auto-Close on Drop)"]
    W --> C["Daily Close + VCP Chain Link (--remember)"]
    C --> DL["Work Top 3 Actions + omni-one done"]
    DL --> M["Close Memory: Cost Catalog + EWMA Velocity"]
    M --> D30["Day 30: $0 Risk Streak + Unbroken Audit Chain"]
    D30 --> W
```

---

## 1. Zero-Effort Inbox Watcher (`omni-one watch`)

Tired of running commands every morning? Point `omni-one watch` at your exports folder and forget about it — whenever you save fresh Shopify/Etsy CSVs or snap an invoice photo into that folder, Omni-One automatically runs a fresh verified close and updates `morning_brief.html`:

```bash
omni-one watch \
  --folder ./data/inbox/my_shop \
  --out ./close_today \
  --shop "Maya's Handmade" \
  --remember
```

### Built-In Safety Guardrails (`src/omni_one/packs/watcher.py`)
- **Smart Debounce:** Waits for two identical folder fingerprints (`debounce_sec` apart) so half-written browser exports never trigger partial closes.
- **Ignores Noise Automatically:** Skips dotfiles, `.tmp`, `.part`, `.crdownload`, `.download`, Office lock files (`~$*`), and `__pycache__`.
- **Anti-Loop Protection:** Refuses to write `--out` inside the watched `--folder` (preventing infinite trigger loops).
- **System-Root & Symlink Guard:** Blocks dangerous roots (`/etc`, `/proc`, `/sys`, `/root`) and ignores escaping symlinks.
- **Skip Unchanged:** Persists the last-closed state hash in `LocalStore` so restarting the watcher never wastes cycles on unchanged files.

---

## 2. Persistent Done-List — Zero Re-Nagging (`checklist` & `done`)

Classic dashboards nag you about the exact same customer message or reorder alert every time you refresh. Omni-One v2.1's `ActionChecklist` (`src/omni_one/packs/action_checklist.py`) gives every actionable item a deterministic ID (`chk_<category>_<hash>`) and persists completions in a lock-free atomic JSON file (`data/checklists/<shop>.json`):

```bash
# See what is still open for your shop (sorted P0 -> P1 -> P2, replies -> reorders -> leaks -> tax)
omni-one checklist --shop "Maya's Handmade"

# Mark an item finished by item_id or list index (with an optional note)
omni-one done chk_reply_a1b2c3d4 --shop "Maya's Handmade" --note "Reshipped via USPS #9400..."
```

- **Zero DuckDB lock contention:** Stored atomically via `atomic_write_json` (temp file + `fsync` + `os.replace`) so CLI, watcher, API, and MCP never collide.
- **Remembers across re-runs:** Re-running today's close after dropping a new invoice photo keeps already-completed replies and POs checked off.

---

## 3. Longitudinal Memory & Automatic Supplier Cost-Drift Alerts (`--remember`)

Passing `--remember` (enabled by default in ongoing habits) activates `CloseMemory` (`src/omni_one/packs/close_memory.py`):

1. **Persistent Supplier Cost Catalog:** Drop your supplier invoice *once* on Day 1. On Day 2 through Day 30, even when you only drop order CSVs, Omni-One remembers your exact verified unit COGS (`source: cost_memory`) instead of falling back to a 30% guess.
2. **Automatic `>= 5%` Cost-Drift Alerts:** The moment a new supplier invoice charges `>= 5%` more per unit than last month (e.g. canvas totes silently rising from `$4.00` to `$4.50`, `+12.5%`), Omni-One automatically adds a `supplier_cost_drift` leak citing both the new and prior invoices!
3. **EWMA Velocity Learning (`alpha = 0.35`):** Smooths noisy single-day spikes and computes empirical demand standard deviation for statistical safety stock.
4. **Day-over-Day Deltas & Clean-Close Streak:** Check your trajectory anytime:

```bash
omni-one history --shop "Maya's Handmade" --limit 30
```

Prints:
- Unbroken longitudinal hash-chain verification (`GENESIS -> seq #1 -> ... -> seq #30`)
- Clean-close streak (`money_at_risk_usd == $0`) — current & all-time best
- Margin trend (`improving` / `stable` / `eroding` with exact point delta)
- Number of SKUs persisted in your Supplier Cost Catalog

---

## Three Real-World Merchant Routines

### Persona 1 — Maya (Solo Handmade Maker · Etsy + Shopify + IG DMs)
- **Setup:** Uses the **Daily Close PWA** in **Simple View** (`⚡ Simple View`) on her laptop with coffee at 8:00 AM.
- **Routine (4 min):** Exports Etsy + Shopify CSVs, drops them + her `instagram_dm.txt` into the browser dropzone, pastes 2 reply drafts, checks the **Safe-to-Spend Tax Vault** (`25%` tax reserve) before transferring owner pay, and clicks **⬇ CSV** once a week for her bookkeeper.
- **Result:** Zero surprise quarterly tax bills; caught a `$4.00 -> $4.60` canvas supplier hike on Day 14.

### Persona 2 — Carlos (4-Person Omnichannel Brand · Shopify + Amazon + TikTok + Stripe)
- **Setup:** Runs `omni-one watch --folder ~/ShopInbox --out ~/ShopClose --remember --budget 2500` in the background, plus **Claude Desktop** connected via `omni-one mcp install --client claude`.
- **Routine (5 min):** Ops lead saves morning exports to `~/ShopInbox`; `morning_brief.html` refreshes in 1 second. Carlos asks Claude *"Which SKUs are in STOCKOUT_EMERGENCY and how should I split $2,500 restock cash?"* — Claude invokes Omni-One's deterministic knapsack optimizer without inventing a single digit. Completed tasks get marked via `omni-one done`.
- **Result:** Eliminated GMV double-counting between Shopify & Stripe payouts; spotted `$312` in Amazon fee creep and shifted 30% of repeat buyers to direct checkout.

### Persona 3 — Priya (Fractional CFO Supporting 8 E-Commerce Clients)
- **Setup:** Each client runs `omni-one close --remember` and emails `close.csv` + `proof.json` (or `disclosure_proof.json` for lender packets).
- **Routine (60 sec/client):** Drops each client's bundle into [`web/accountant/index.html`](../../web/accountant/index.html) offline, verifies the VCP SHA-256 Merkle seal in Section 8b, reviews the 5-marketplace fee benchmark table, ticks the 6-step reconciliation checklist, and prints to PDF for month-end close.
- **Result:** Cuts monthly client audit prep from 3 hours to 15 minutes with mathematical tamper resistance.

---

**Next:** [05 — Connect Claude, Cursor & Windsurf in 10 Seconds (MCP AI Copilot Guide) →](./05-mcp-ai-copilot-guide.md)
