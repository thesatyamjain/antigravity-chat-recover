import time, glob, os
from cdp_helper import AntigravityCDP

cdp = AntigravityCDP()

all_rows_js = """
(() => {
    const el = document.querySelector('[data-testid="conversation-list-sidebar"]');
    if (!el) return {error: "sidebar not found"};
    const key = Object.keys(el).find(k => k.startsWith('__reactFiber$'));
    let fiber = el[key];
    while (fiber) {
        if (fiber.memoizedProps && fiber.memoizedProps.items) {
            const items = fiber.memoizedProps.items;
            const rows = items.filter(it => it.type === 'row');
            const headers = items.filter(it => it.type === 'header' || it.type === 'section-header');
            return {
                totalItems: items.length,
                totalRows: rows.length,
                totalHeaders: headers.length,
                rowIds: rows.map(r => r.id),
                headerLabels: headers.map(h => h.label || h.title)
            };
        }
        fiber = fiber.return;
    }
    return {error: "items not found in fiber"};
})()
"""

res = cdp.evaluate(all_rows_js)
print("UI Sidebar State:")
print("  Total items:", res.get("totalItems"))
print("  Total conversation rows:", res.get("totalRows"))
print("  Total headers/projects:", res.get("totalHeaders"))
print("  Headers count:", len(res.get("headerLabels", [])))

conv_dir = r"C:\Users\hp\.gemini\antigravity\conversations"
db_ids = set(os.path.basename(f)[:-3] for f in glob.glob(os.path.join(conv_dir, "*.db")))
pb_ids = set(os.path.basename(f)[:-3] for f in glob.glob(os.path.join(conv_dir, "*.pb")))

row_ids = res.get("rowIds", [])
print(f"\nDetailed row breakdown ({len(row_ids)} total rows rendered):")
db_cnt = sum(1 for cid in row_ids if cid in db_ids)
pb_cnt = sum(1 for cid in row_ids if cid in pb_ids)
print(f"  SQLite DB rows:   {db_cnt}")
print(f"  Protobuf PB rows: {pb_cnt}")
print(f"  Other/Unknown:    {len(row_ids) - db_cnt - pb_cnt}")

cdp.close()
