# GridBalance — Public Webpage & Embeddable Widget

This folder contains a **100% static, zero-backend web viewer** ([index.html](file:///d:/Bowman's%20Driver%20Distibution%20Application/web/index.html)) that renders:
- Series-aware KPI cards (**Benchmark Score / Cutoffs**, **2-Tier** or **3-Tier** class counts, **On the Bubble**, and **Season Movement** — plus **Rack & Stack** cards for prototype classes)
- Interactive **Driver Score Distribution** chart + **Benchmark Trend** chart (supporting 0-tier, 2-tier, and 3-tier splits across **IMSA**, **WEC**, and **GT World Challenge**)
- Searchable, filterable, sortable **Driver Placement** table (with **League Roster** and **Projected Class** side by side), click-to-inspect race history, multi-season historical trends, and a **Power Ranking PNG Studio**

It works with both **Season Distribution** and **Pre-Season Testing** snapshots exported from `GridBalance.exe`.

---

## Option 1: Host Once, Update by Uploading `data.json` (Recommended for a League Website)

1. Host `web/index.html` on any static web host (GitHub Pages, Netlify, Cloudflare Pages, Vercel, or your league web server).
2. After each race in `GridBalance.exe`, click **Export ▾ → Export Web Snapshot (.json)** and save/upload it as **`data.json`** in the same folder as `index.html`.
3. Visitors automatically see the latest standings on page load—and anyone can also drag & drop or click **Upload Snapshot JSON** to view any exported snapshot.

### Embedding as an Object on an Existing Webpage (`<iframe>`)
Add `?embed=1` to hide the upload button and tighten margins so it embeds cleanly inside WordPress, Wix, Squarespace, Webflow, or custom HTML:

```html
<iframe
  src="https://your-site.com/standings/index.html?embed=1"
  style="width: 100%; min-height: 1100px; border: none; border-radius: 10px; background: #0b0f17;"
  loading="lazy"
  title="GridBalance Standings">
</iframe>
```

You can also point to a specific JSON URL via `?data=...`:
```html
https://your-site.com/standings/index.html?embed=1&data=https://your-site.com/standings/gtwc.json
```

---

## Option 2: Export a Single Self-Contained `.html` File from the Desktop App

In `GridBalance.exe`, click **Export ▾ → Export Standalone Webpage (.html)**.
This produces a single HTML file with your active series standings **already embedded inside it**—ready to upload directly to your site, embed in an `<iframe>`, or open locally in any browser with no extra files required.
