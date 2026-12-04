# EOR GTD Distribution — Public Webpage & Embeddable Widget

This folder contains a **100% static, zero-backend web viewer** ([index.html](file:///d:/EOR%20GTD%20Distribution/web/index.html)) that renders:
- **Benchmark Score**, **GTD Pro**, **GTD**, **On the Bubble**, and **Season Movement** KPI cards
- Interactive **Driver Score Distribution & Benchmark Score** chart + **Benchmark Trend** chart
- Searchable, filterable, sortable **Driver Placement** table (with **League Roster** and **Projected Class** side by side) and click-to-inspect race history

It works with both **Season Distribution** and **Pre-Season Testing** snapshots exported from `EOR_GTD_Distribution.exe`.

---

## Option 1: Host Once, Update by Uploading `data.json` (Recommended for a League Website)

1. Host `web/index.html` on any static web host (GitHub Pages, Netlify, Cloudflare Pages, Vercel, or your league web server).
2. After each race in `EOR_GTD_Distribution.exe`, click **Export ▾ → Export Web Snapshot (.json)** and save/upload it as **`data.json`** in the same folder as `index.html`.
3. Visitors automatically see the latest standings on page load—and anyone can also drag & drop or click **Upload Snapshot JSON** to view any exported snapshot.

### Embedding as an Object on an Existing Webpage (`<iframe>`)
Add `?embed=1` to hide the upload button and tighten margins so it embeds cleanly inside WordPress, Wix, Squarespace, Webflow, or custom HTML:

```html
<iframe
  src="https://your-site.com/eor/index.html?embed=1"
  style="width: 100%; min-height: 1100px; border: none; border-radius: 10px; background: #0b0f17;"
  loading="lazy"
  title="EOR GTD Distribution Standings">
</iframe>
```

You can also point to a specific JSON URL via `?data=...`:
```html
https://your-site.com/eor/index.html?embed=1&data=https://your-site.com/eor/season2.json
```

---

## Option 2: Export a Single Self-Contained `.html` File from the Desktop App

In `EOR_GTD_Distribution.exe`, click **Export ▾ → Export Standalone Webpage (.html)**.
This produces a single HTML file with your current standings **already embedded inside it**—ready to upload directly to your site, embed in an `<iframe>`, or open locally in any browser with no extra files required.
