# R14 — Operator Interface: Accessibility, Tokens and Rendering

> **Status:** Research note dated 2026-12-24, checked against commit `4077d0b`. It gives measurable acceptance criteria for
> the open UI findings (UI-01 to UI-13, PY-12) in the [QA audit](../engineering/QA_AUDIT_2026-12-25.md).
> **Workstream:** R14 · **Last verified:** 2026-12-24

**Evidence legend:** **[FACT]** cited source or cited file · **[CALC]** calculated · **[EST]** estimate ·
**[REC]** Valtoryn recommendation · **[UNRESOLVED]** not established.

## 1. Scope and method

The audit lists what is wrong with `/`, `/wms` and `/twin`. This note answers: what counts as fixed? It uses the web
accessibility standard, published security guidance and the three.js manual. No screen reader or user test was run.

## 2. Findings

### 2.1 Accessibility targets

WCAG 2.2 level AA [R14-S01] sets the following limits. The right column is the audit's measurement or a reading of the code.

| Criterion | Requirement [FACT] | Our state |
|---|---|---|
| 1.4.3 Contrast | 4.5:1 for normal text, 3:1 for large text | About 3.81:1 for dim text |
| 1.4.10 Reflow | Usable at 320 CSS pixels; maps and toolbars that must stay in view are excepted | `/twin` needs 401 pixels |
| 1.4.4 Resize | Text can grow to 200 % without loss | Fixed 8 to 10 pixel labels, not tested |
| 1.4.1 Use of colour | Colour is not the only signal | Not checked for robot states |
| 2.5.8 Target size | At least 24 by 24 CSS pixels, or enough spacing | Not measured |
| 4.1.3 Status messages | Announced without moving focus | Connection errors are stored but not shown |

[FACT] WCAG sets no minimum font size. The 8 to 10 pixel labels are a legibility problem in their own right, not a direct
violation.

### 2.2 Tokens in the browser

- [FACT] The bearer token specification says a token should not be sent in the URL query, because URLs are logged
  [R14-S02].
- [FACT] OWASP advises against keeping sensitive data in `localStorage`; `sessionStorage` is limited to one tab, but one
  cross-site scripting flaw exposes either [R14-S03].
- [FACT] `/wms` keeps its token in `sessionStorage` and sends it in the `Authorization` header. `/twin` has no token support
  at all, so it cannot work when authentication is on.
- [FACT] The API sends no `Content-Security-Policy`. OWASP describes `frame-ancestors` as the replacement for
  `X-Frame-Options` against clickjacking [R14-S04].
- [FACT] Python's documentation says `http.server`, the base of our API server, is not recommended for production
  [R14-S05].

### 2.3 Memory in the 3D view

- [FACT] three.js frees geometry, textures and materials only when `dispose()` is called on each of them; its manual shows a
  tracker that does this for a whole scene [R14-S06].
- [FACT] `WarehouseScene3D.tsx` disposes the controls and the renderer, and removes robots and routes from the scene without
  disposing their geometry or materials.

## 3. Recommendations for Valtoryn

1. [REC] Keep the page shells public and protect all data. The shells contain no site data, and a login form has to load
   before a token exists. Document this; it closes the PY-12 question.
2. [REC] Give `/twin` the token form that `/wms` has, with the same storage key, so one login serves both pages in a tab.
3. [REC] Send `Content-Security-Policy` with `frame-ancestors 'none'` and no inline script. `/wms` needs its script moved to
   a file first.
4. [REC] Acceptance checks: contrast of at least 4.5:1 for every text token, no horizontal scrolling of page controls at 320
   pixels, labels of at least 12 pixels, and a visible, announced message when the connection is lost.
5. [REC] Dispose replaced objects through one helper. Check with `renderer.info.memory`: after 100 scene updates with the
   same robots, the geometry count must not grow.
6. [REC] For a network beyond one trusted host, document a reverse proxy that ends TLS in front of the API.

## 4. Limitations of this research

The interface was not opened in a browser for this note; UI measurements are the audit's. The rows marked "not measured"
are unknown, not passed.

## 5. Unresolved questions

1. Which tasks do operators do on a phone, if any? This decides how far `/twin` should reflow.
2. Are robot states distinguishable without colour?

## 6. Sources

| ID | Title | Organization / author | URL | Published / revision date | Accessed | What it supports |
|---|---|---|---|---|---|---|
| R14-S01 | Web Content Accessibility Guidelines (WCAG) 2.2 | W3C | https://www.w3.org/TR/WCAG22/ | 2024-12-12 | 2026-12-24 | Success criteria and limits |
| R14-S02 | RFC 6750: The OAuth 2.0 Authorization Framework: Bearer Token Usage | IETF | https://www.rfc-editor.org/rfc/rfc6750.txt | 2012-10 | 2026-12-24 | Tokens in headers, not in URLs |
| R14-S03 | HTML5 Security Cheat Sheet | OWASP | https://raw.githubusercontent.com/OWASP/CheatSheetSeries/master/cheatsheets/HTML5_Security_Cheat_Sheet.md | n/a (branch head) | 2026-12-24 | Browser storage advice |
| R14-S04 | Content Security Policy Cheat Sheet | OWASP | https://raw.githubusercontent.com/OWASP/CheatSheetSeries/master/cheatsheets/Content_Security_Policy_Cheat_Sheet.md | n/a (branch head) | 2026-12-24 | `frame-ancestors`, inline scripts |
| R14-S05 | http.server — HTTP servers | Python Software Foundation | https://docs.python.org/3/library/http.server.html | n/a (current docs) | 2026-12-24 | Not recommended for production |
| R14-S06 | three.js manual: Cleanup | three.js authors | https://threejs.org/manual/pages/cleanup.html | n/a (not stated) | 2026-12-24 | Explicit disposal of resources |
