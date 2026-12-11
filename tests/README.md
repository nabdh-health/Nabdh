# Site tests

`serve.py` serves `site/` locally with the exact headers from `netlify.toml` (including the Content Security Policy).
`test_site.js` opens every page at phone, iPad and desktop sizes and reports console errors, CSP violations, failed requests,
missing fonts or images, horizontal overflow, mobile-menu behaviour (tap, keyboard, Escape), broken links, the 404 page,
and WCAG 2.1 AA issues found by axe-core.

```
python3 tests/serve.py . 8080 &
npm install playwright axe-core
node tests/test_site.js http://127.0.0.1:8080 [screenshot-folder]
```
