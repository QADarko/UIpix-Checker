# Contributing to visreg-qa

Thanks for taking the time to contribute!

## Ways to help
- Report bugs
- Suggest features
- Improve docs
- Send pull requests

## Dev setup
```bash
python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e .
python -m playwright install chromium
```

## Running locally
```bash
visreg init
visreg snap
visreg test
python -m http.server 8000  # then open http://localhost:8000/reports/index.html
```

## Pull requests
- Branch from `main`
- Run `visreg test` and ensure all checks pass
- Add/update tests and docs when needed
- Use a clear PR title prefixed with `feat:`, `fix:`, `docs:`, or `chore:`
