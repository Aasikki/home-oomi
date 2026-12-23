# Repository guidance

## Integration
- Domain: `oma_oomi` (`OmaOomi` display name; repo and HACS name `home-oomi` / `Home Oomi`), `cloud_polling`, depends on `recorder`.
- Architecture: `ConfigEntry` setup/unload in `__init__.py` with 15-minute polling, persisted state, dispatcher signals, recorder statistics import, and `Platform.SENSOR`. Prefer `DataUpdateCoordinator` if refactoring shared polling.
- Auth: Keycloak OIDC on `kirjaudu.oomi.fi` (authorization-code flow with PKCE, public client `oma-oomi-web`, refresh-token persistence); every API call needs `Authorization`, `x-oomi-id`, `x-app-platform`, and `x-app-version` headers. The endpoint contract lives in `OMAOOMI_API.md` (single source of truth).
- CI & Releases: GitHub Actions in `.github/workflows/` runs `hassfest.yaml` and `validate.yaml`; `release.yml` packages the zip named in `hacs.json`. No local `tests/` suite is configured.

## Responsibility map
- `custom_components/oma_oomi/__init__.py`: ConfigEntry setup/unload, 15-minute polling, and dispatcher updates.
- `custom_components/oma_oomi/api.py`: token storage and expiry handling, contract parsing, authenticated JSON requests, and hourly usage fetches.
- `custom_components/oma_oomi/auth.py`: Keycloak authorization-code login (PKCE S256), token refresh, and userinfo customer-id resolution.
- `custom_components/oma_oomi/stats.py`: persisted-state loading/rebuild, energy and cost statistic metadata, and the hourly recorder-statistics import.
- `custom_components/oma_oomi/config_flow.py`: username/password flow, metering-point selection, validation, duplicate abort, and entry creation.
- `custom_components/oma_oomi/const.py`: domain, credential/contract keys, Keycloak and API URLs, update signal, and shared constants.
- `custom_components/oma_oomi/sensor.py`: four sensor entities — consumption and cost, each as a running total and today's completed value.
- `OMAOOMI_API.md`: reverse-engineered OmaOomi API reference used by `api.py`.
- `custom_components/oma_oomi/translations/en.json`: English config-flow labels, errors, abort text, and sensor names.
- `custom_components/oma_oomi/translations/fi.json`: Finnish config-flow labels, errors, abort text, and sensor names.

## Strict rules
- Never search or read `.git/`, `__pycache__/`, `.venv/`, `venv/`, `.pytest_cache/`, `.ruff_cache/`, `node_modules/`, or `custom_components/oma_oomi/brand/`.
- Do not inspect or edit `translations/` or `.github/` unless UI text, entity names, or CI workflows explicitly need changes.
- Keep this `AGENTS.md` synchronized and strictly under 45 lines whenever Python modules or platforms are added, renamed, or removed.
