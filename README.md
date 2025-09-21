# UIpix Checker (Python)  🖼️🔍

Lightweight **visual regression testing** for the web: **capture screenshots**, compare **pixel-by-pixel**, and ship UI with confidence.

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](#)
[![Made with Playwright](https://img.shields.io/badge/Playwright-✓-blue)](#)
[![CI](https://img.shields.io/badge/CI-GitHub%20Actions-blue)](#)

---

## ✨ Features
- 🚀 **One-liner CLI**: `uipix init | snap | test | approve`
- 🧭 **Target anything**: full page or CSS selector
- 🎯 **Thresholds**: allow tiny diffs (e.g., 1%)
- 🧱 **Ignore Regions**: mask dynamic areas by rectangle
- 🧾 **HTML Reports**: baseline | current | diff side-by-side
- 🧪 **CI-ready**: GitHub Actions workflow included

---

## 📦 Install
```bash
pip install -e .
python -m playwright install chromium
```

## 🛠️ Usage
```bash
# Initialize sample config + structure
uipix init

# First-time: capture baselines
uipix snap

# Compare current vs baseline and produce ./reports/index.html
uipix test

# Accept intentional changes
uipix approve
```

## ⚙️ Config (YAML)
```yaml
threshold: 0.01
viewport: { width: 1366, height: 768 }
tests:
  - id: home_full
    url: https://example.com
    full_page: true

  - id: search_box
    url: https://example.com
    selector: "input[type='text']"
    ignore:
      - [100, 200, 300, 60]   # x, y, w, h
```

## 📊 Reports
- Output: `reports/index.html`
- Artifacts: `screenshots/baseline`, `screenshots/current`, `screenshots/diff`

Serve locally:
```bash
python -m http.server 8000  # open http://localhost:8000/reports/index.html
```

## 🧩 How it works
1) Playwright (Chromium) takes screenshots  
2) Pillow+NumPy compare pixels  
3) Differences are highlighted and summarized as %  
4) HTML report shows visual evidence

## 🧯 Troubleshooting
- **Fonts/layout differ in CI** → pin viewport, install fonts/packages in CI image
- **Flaky diffs** → add `ignore` regions, wait for selector, reduce animations
- **Missing baseline** → run `uipix snap` first

## 🗺 Roadmap
See [ROADMAP](./ROADMAP.md).

## 🤝 Contributing
See [CONTRIBUTING](./CONTRIBUTING.md) and our [Code of Conduct](./CODE_OF_CONDUCT.md).

## 🔐 Security
See [SECURITY](./SECURITY.md).

## 📜 License
[MIT](./LICENSE)


## 📱 Device & Scale (New)
UIpix Checker supports **Playwright device emulation** and custom **deviceScaleFactor (DPR)** per test.

```yaml
threshold: 0.01
viewport: { width: 1366, height: 768 }   # global default

tests:
  # Desktop profile with custom viewport
  - id: home_desktop
    url: https://example.com
    full_page: true
    viewport: { width: 1440, height: 900 }

  # Mobile profile using Playwright preset (UA, DPR, touch, viewport)
  - id: home_iphone12
    url: https://example.com
    device: "iPhone 12"
    full_page: true

  # Desktop with high DPR (retina-like)
  - id: home_dpr2
    url: https://example.com
    viewport: { width: 1280, height: 800 }
    deviceScaleFactor: 2
```

**Tips**  
- Keep **separate baselines** per profile (different viewport/device/DPR change pixels).  
- Avoid manual browser zoom; use viewport/device/DPR instead.  
- Mask dynamic areas via `ignore:` rectangles to reduce noise.  
