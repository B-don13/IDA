# IDA development
P1 production implementation initiated 2026-12-16. Integrated app source and hosted production-entrypoint tests; no final release. See canonical implementation plan in AGENTS.md. Test outcome pending; do not treat source commit as acceptance. P2–P5 remain in scope. 
Developer startup: Python 3.12; pip install -r requirements.txt; python -m playwright install chromium; npm install; npm run build:capture; python -m ida. The app uses normal persistent browser sign-in. Tests: python tests/integrated.py (native display or Xvfb). 
