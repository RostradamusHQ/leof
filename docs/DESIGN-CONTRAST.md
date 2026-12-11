# Design contrast (WCAG AA)

Computed with the WCAG 2.x relative-luminance formula for the palette in `assets/css/leof.css` (theme v2). Normal text needs 4.5:1; large text and UI components need 3:1. Gold is reserved for major headings, championships and accents; it passes 4.5:1 on every background anyway.

| Foreground | Background | Ratio | Use | AA |
|---|---|---|---|---|
| text (ivory-white) #fbf8f0 | page ink #0b0614 | 18.84:1 | primary text, stat values | pass (≥4.5) |
| text (ivory-white) #fbf8f0 | header/footer black #07030d | 19.25:1 | primary text, stat values | pass (≥4.5) |
| text (ivory-white) #fbf8f0 | band #150b26 | 17.86:1 | primary text, stat values | pass (≥4.5) |
| text (ivory-white) #fbf8f0 | section surface #1d1035 | 16.80:1 | primary text, stat values | pass (≥4.5) |
| text (ivory-white) #fbf8f0 | card #2b1b4a | 14.57:1 | primary text, stat values | pass (≥4.5) |
| text (ivory-white) #fbf8f0 | card raised/table head/hover #38255e | 12.41:1 | primary text, stat values | pass (≥4.5) |
| text-2 #d9d0ea | page ink #0b0614 | 13.48:1 | secondary text, captions | pass (≥4.5) |
| text-2 #d9d0ea | header/footer black #07030d | 13.78:1 | secondary text, captions | pass (≥4.5) |
| text-2 #d9d0ea | band #150b26 | 12.78:1 | secondary text, captions | pass (≥4.5) |
| text-2 #d9d0ea | section surface #1d1035 | 12.02:1 | secondary text, captions | pass (≥4.5) |
| text-2 #d9d0ea | card #2b1b4a | 10.42:1 | secondary text, captions | pass (≥4.5) |
| text-2 #d9d0ea | card raised/table head/hover #38255e | 8.88:1 | secondary text, captions | pass (≥4.5) |
| text-3 #bdb1d6 | page ink #0b0614 | 9.92:1 | tertiary (not used for body) | pass (≥4.5) |
| text-3 #bdb1d6 | header/footer black #07030d | 10.14:1 | tertiary (not used for body) | pass (≥4.5) |
| text-3 #bdb1d6 | band #150b26 | 9.41:1 | tertiary (not used for body) | pass (≥4.5) |
| text-3 #bdb1d6 | section surface #1d1035 | 8.85:1 | tertiary (not used for body) | pass (≥4.5) |
| text-3 #bdb1d6 | card #2b1b4a | 7.67:1 | tertiary (not used for body) | pass (≥4.5) |
| text-3 #bdb1d6 | card raised/table head/hover #38255e | 6.54:1 | tertiary (not used for body) | pass (≥4.5) |
| gold #e6b83c | page ink #0b0614 | 10.74:1 | major headings (large), accents | pass (≥3) |
| gold #e6b83c | header/footer black #07030d | 10.98:1 | major headings (large), accents | pass (≥3) |
| gold #e6b83c | band #150b26 | 10.19:1 | major headings (large), accents | pass (≥3) |
| gold #e6b83c | section surface #1d1035 | 9.58:1 | major headings (large), accents | pass (≥3) |
| gold #e6b83c | card #2b1b4a | 8.31:1 | major headings (large), accents | pass (≥3) |
| gold #e6b83c | card raised/table head/hover #38255e | 7.08:1 | major headings (large), accents | pass (≥3) |
| gold-hi #f5cf63 | page ink #0b0614 | 13.32:1 | championship accents | pass (≥3) |
| gold-hi #f5cf63 | header/footer black #07030d | 13.61:1 | championship accents | pass (≥3) |
| gold-hi #f5cf63 | band #150b26 | 12.63:1 | championship accents | pass (≥3) |
| gold-hi #f5cf63 | section surface #1d1035 | 11.88:1 | championship accents | pass (≥3) |
| gold-hi #f5cf63 | card #2b1b4a | 10.30:1 | championship accents | pass (≥3) |
| gold-hi #f5cf63 | card raised/table head/hover #38255e | 8.77:1 | championship accents | pass (≥3) |
| link #d8c8ff | page ink #0b0614 | 12.97:1 | links in body/tables | pass (≥4.5) |
| link #d8c8ff | header/footer black #07030d | 13.26:1 | links in body/tables | pass (≥4.5) |
| link #d8c8ff | band #150b26 | 12.30:1 | links in body/tables | pass (≥4.5) |
| link #d8c8ff | section surface #1d1035 | 11.57:1 | links in body/tables | pass (≥4.5) |
| link #d8c8ff | card #2b1b4a | 10.03:1 | links in body/tables | pass (≥4.5) |
| link #d8c8ff | card raised/table head/hover #38255e | 8.55:1 | links in body/tables | pass (≥4.5) |

| Pair | Ratio | Threshold | Result |
|---|---|---|---|
| chip win (#a8f3c3 on #123c26) | 9.57:1 | 4.5 | pass |
| chip loss (#ffc2cb on #4a1824) | 9.56:1 | 4.5 | pass |
| chip tie (#e4def5 on #33304a) | 9.66:1 | 4.5 | pass |
| chip playoff (#c6d8ff on #1c2d57) | 9.39:1 | 4.5 | pass |
| chip champion (#1b1100 on #e6b83c) | 10.02:1 | 4.5 | pass |
| chip runner-up (#f0eefb on #3d3a52) | 9.52:1 | 4.5 | pass |
| chip third (#ffd9b3 on #4a2f1b) | 9.24:1 | 4.5 | pass |
| chip muted text-2 on surface (#d9d0ea on #1d1035) | 12.02:1 | 4.5 | pass |
| warning text on tinted amber (≈ on #2a2020) (#fbf8f0 on #34261f) | 13.71:1 | 4.5 | pass |
| warning icon/label #ffd08a on tint (#ffd08a on #34261f) | 10.15:1 | 4.5 | pass |
| winner score gold-hi on card (championship) (#f5cf63 on #2b1b4a) | 10.30:1 | 4.5 | pass |
| gold border/UI vs surface (3:1) (#e6b83c on #1d1035) | 9.58:1 | 3 | pass |
| bracket connector #c2a461 vs band (3:1) (#c2a461 on #1d1035) | 7.45:1 | 3 | pass |
| table header text on #38255e (#fbf8f0 on #38255e) | 12.41:1 | 4.5 | pass |
| gold h2 on surface (#e6b83c on #1d1035) | 9.58:1 | 4.5 | pass |
| chart bar default #8f74d6 vs surface (3:1 UI) (#8f74d6 on #1d1035) | 4.79:1 | 3 | pass |
| chart bar playoff #7ea0f0 vs surface (#7ea0f0 on #1d1035) | 6.94:1 | 3 | pass |
| chart bar gold vs surface (#e6b83c on #1d1035) | 9.58:1 | 3 | pass |
| nav text on header (#fbf8f0 on #07030d) | 19.25:1 | 4.5 | pass |

### Added in v2.1

| Pair | Ratio | Needs | Result |
|---|---|---|---|
| Search input text on card (#fbf8f0 on #2b1b4a) | 14.57:1 | 4.5:1 | pass |
| Search placeholder (text-2) on card (#d9d0ea on #2b1b4a) | 10.42:1 | 4.5:1 | pass |
| Search placeholder on focused input bg (#d9d0ea on #38255e) | 8.88:1 | 4.5:1 | pass |
| Result type label (text-2) on raised hover (#d9d0ea on #38255e) | 8.88:1 | 4.5:1 | pass |
| Sticky team column text on #1d1035 (#fbf8f0 on #1d1035) | 16.80:1 | 4.5:1 | pass |
| Sticky team column text on striped #251a3d (#fbf8f0 on #251a3d) | 15.29:1 | 4.5:1 | pass |
| Sticky team column link on striped #251a3d (#d8c8ff on #251a3d) | 10.53:1 | 4.5:1 | pass |
| Sticky column text on hover #3a2f3f (#fbf8f0 on #3a2f3f) | 11.93:1 | 4.5:1 | pass |
| Sticky column link on hover #3a2f3f (#d8c8ff on #3a2f3f) | 8.22:1 | 4.5:1 | pass |
| Hamburger button text on card (#fbf8f0 on #2b1b4a) | 14.57:1 | 4.5:1 | pass |
| Hamburger icon bars vs card (UI 3:1) (#fbf8f0 on #2b1b4a) | 14.57:1 | 3:1 | pass |
| Focus ring #f5cf63 vs page (UI 3:1) (#f5cf63 on #0b0614) | 13.32:1 | 3:1 | pass |
| Focus ring #f5cf63 vs card (UI 3:1) (#f5cf63 on #2b1b4a) | 10.30:1 | 3:1 | pass |
| Refresh stamp (text-2) on page band (#d9d0ea on #0b0614) | 13.48:1 | 4.5:1 | pass |
| Footer refresh stamp text on header/footer black (#fbf8f0 on #07030d) | 19.25:1 | 4.5:1 | pass |
| Story label (text-2) on striped row ≈#251a3d (#d9d0ea on #251a3d) | 10.95:1 | 4.5:1 | pass |
| Champion-node name gold on #2f2110..#4a3414 (#e6b83c on #4a3414) | 6.30:1 | 4.5:1 | pass |
| Champion-node owner ivory on #4a3414 (#fbf8f0 on #4a3414) | 11.04:1 | 4.5:1 | pass |
| Bracket card text on card #2b1b4a (loser team text-2) (#d9d0ea on #2b1b4a) | 10.42:1 | 4.5:1 | pass |

## Added in v3 (design system pass)

| Pair | Foreground | Background | Ratio | Needs | Result |
|---|---|---|---|---|---|
| Winner score / name | text `#fbf8f0` | card `#2b1b4a` | 14.57:1 | 4.5:1 | PASS |
| Loser score / name (dimmed) | text-2 `#d9d0ea` | card `#2b1b4a` | 10.42:1 | 4.5:1 | PASS |
| Manager line on card | text-3 `#bdb1d6` | card `#2b1b4a` | 7.67:1 | 4.5:1 | PASS |
| Loser score on title card (gradient start) | text-2 `#d9d0ea` | #3b2c18 `#3b2c18` | 9.08:1 | 4.5:1 | PASS |
| Winner on title card | text `#fbf8f0` | #3b2c18 `#3b2c18` | 12.69:1 | 4.5:1 | PASS |
| FINAL badge text | gold-hi `#f5cf63` | card-hi `#38255e` | 8.77:1 | 4.5:1 | PASS |
| Championship tag on title card | gold-hi `#f5cf63` | #3b2c18 `#3b2c18` | 8.97:1 | 4.5:1 | PASS |
| Margin text | text-2 `#d9d0ea` | card `#2b1b4a` | 10.42:1 | 4.5:1 | PASS |
| Box score CTA link | link `#d8c8ff` | card `#2b1b4a` | 10.03:1 | 4.5:1 | PASS |
| Achievement kicker / Receives label | gold-hi `#f5cf63` | card `#2b1b4a` | 10.30:1 | 4.5:1 | PASS |
| Achievement sub text | text-2 `#d9d0ea` | card `#2b1b4a` | 10.42:1 | 4.5:1 | PASS |
| Position pill | text-2 `#d9d0ea` | card-hi `#38255e` | 8.88:1 | 4.5:1 | PASS |
| Playoff Watch small text | text-2 `#d9d0ea` | card `#2b1b4a` | 10.42:1 | 4.5:1 | PASS |
| Playoff Watch body | text `#fbf8f0` | surface `#1d1035` | 16.80:1 | 4.5:1 | PASS |
| Trade manager line | text-3 `#bdb1d6` | surface `#1d1035` | 8.85:1 | 4.5:1 | PASS |
| Rivalry record leader | gold-hi `#f5cf63` | card `#2b1b4a` | 10.30:1 | 4.5:1 | PASS |
| Rivalry record dash / caption | text-3 `#bdb1d6` | card `#2b1b4a` | 7.67:1 | 4.5:1 | PASS |
| Sort arrow on header | gold-hi `#f5cf63` | card-hi `#38255e` | 8.77:1 | 4.5:1 | PASS |
| Filter label | text-2 `#d9d0ea` | card `#2b1b4a` | 10.42:1 | 4.5:1 | PASS |
| Filter input text | text `#fbf8f0` | ink `#0b0614` | 18.84:1 | 4.5:1 | PASS |
| Dropdown menu link | text `#fbf8f0` | surface `#1d1035` | 16.80:1 | 4.5:1 | PASS |
| Breadcrumb link | link `#d8c8ff` | ink `#0b0614` | 12.97:1 | 4.5:1 | PASS |
| Breadcrumb current page | text-2 `#d9d0ea` | ink `#0b0614` | 13.48:1 | 4.5:1 | PASS |
| Current week chip | #1b1100 `#1b1100` | gold `#e6b83c` | 10.02:1 | 4.5:1 | PASS |
| Prev/next direction label | text-2 `#d9d0ea` | card `#2b1b4a` | 10.42:1 | 4.5:1 | PASS |
| VS shield wordmark | ivory `#fbf8f0` | shield face `#2b1b4a` | 14.57:1 | 3.0:1 | PASS |
| VS shield rim (non-text) | gold `#e6b83c` | card `#2b1b4a` | 8.31:1 | 3.0:1 | PASS |
| Card border on hover (non-text) | gold `#e6b83c` | card `#2b1b4a` | 8.31:1 | 3.0:1 | PASS |
| Playoff Watch border (non-text) | #4a69b8 `#4a69b8` | surface `#1d1035` | 3.40:1 | 3.0:1 | PASS |
| Quick-link pill text | text `#fbf8f0` | card `#2b1b4a` | 14.57:1 | 4.5:1 | PASS |

All 30 new pairs pass: True. Lowest text ratio: 7.67:1.
