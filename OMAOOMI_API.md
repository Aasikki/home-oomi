# OmaOomi (omaoomi.fi) unofficial API — DevTools capture notes
Reverse-engineered from the logged-in web app (SPA "OmaOomi 2.0", Expo/React) on 2026-12-21.
All tokens, cookies, customer numbers, names, addresses, contract IDs and GSRNs are placeholders.

## Hosts
- Web app: `https://omaoomi.fi` (SPA; OIDC tokens persist in localStorage key `user_storage`, not cookies)
- REST API: `https://api.omaoomi.fi/api/v1` (Azure Front Door; CORS allows only `https://omaoomi.fi`)
- Auth: Keycloak realm `Oomi` at `https://kirjaudu.oomi.fi/auth/realms/Oomi` (OIDC discovery: `GET .../.well-known/openid-configuration`)

## Authentication (Keycloak OIDC, public client, no secret)
Token endpoint (verified live capture — the SPA's session refresh):
- `POST https://kirjaudu.oomi.fi/auth/realms/Oomi/protocol/openid-connect/token`
- Content-Type: `application/x-www-form-urlencoded`
- Body: `grant_type=refresh_token&client_id=oma-oomi-web&refresh_token=<REFRESH_TOKEN>`
- Response: `{"access_token":"<JWT>","expires_in":300,"refresh_expires_in":43200,"refresh_token":"<JWT>","token_type":"Bearer","id_token":"<JWT>","session_state":"<ID>","scope":"openid profile email"}`
- Access token TTL **300 s**, refresh TTL **43 200 s (12 h)**; each refresh returns a new refresh token.
- Realm supports grants: `authorization_code`, `password`, `refresh_token`, `device_code`, ...
- HA integration login (verified): the SPA's authorization-code flow — GET `.../auth` with `client_id=oma-oomi-web&redirect_uri=https://omaoomi.fi/callback&response_type=code&scope=openid&code_challenge=<S256>&code_challenge_method=S256`, POST `username`/`password`/`credentialId` to the `kc-form-login` form action, take `code` from the 302 Location, exchange at the token endpoint (`grant_type=authorization_code` + `code_verifier`).
- `grant_type=password` is REJECTED for this client (verified: HTTP 400 `unauthorized_client` "Client not allowed for direct access grants") despite the realm advertising the grant.
- No CSRF tokens; API calls need no cookies.

## Required request headers (verified: Bearer alone -> HTTP 400; all four -> 200)
- `Authorization: Bearer <ACCESS_TOKEN>`
- `x-oomi-id: OOMI-XXXXXXX` (customer number; obtain from `GET /api/v1/customer`)
- `x-app-platform: web` and `x-app-version: web`
- `Accept: application/json` (browser also sends `Origin: https://omaoomi.fi`)

## Endpoints (all GET, JSON responses)
- `GET /api/v1/config` — app config incl. auth issuer/clientId/redirectUri, feature flags (no Bearer seen).
- `GET /api/v1/customer` — customer + `contracts[]`; each has `id`, `meteringPoint.gsrn`, `address`. The metering-point/contract listing for the config-flow picker.
- `GET /api/v1/contracts/{contractId}` — contract detail: products, prices, fixed-price windows.
- `GET /api/v1/fixed-price-periods?contractId={contractId}`
- Consumption (the main endpoint):
  `GET /api/v1/meteringtimeseries/consumptionrange/{contractId}/Sales/{start}/{end}/{Day|Week|Month|Year|Hour}?includeCostsByType=true&skipFirstAndLastAvailable={bool}&isLastAvailableFullDay={bool}`
  - `{contractId}` = contract `id` from `/customer` (NOT the GSRN); `Sales` is a fixed literal.
  - Path dates `YYYY-MM-DD` (Helsinki); row suffix sets resolution: `Day`=hourly, `Week`/`Month`=daily, `Year`=monthly, `Hour`=raw 15-min intervals (`startTime == endTime`).
  - App uses `skipFirstAndLastAvailable=true&isLastAvailableFullDay=true` for Day/Week/Hour, `false&false` for Month/Year overviews.
- `GET /api/v1/meteringtimeseries/consumptionsummary/{contractId}/{date}` —
  `{currentMonth,previousMonth,currentMonthLastYear,last7Days}.{periodStart,periodEnd,consumption}`
- `GET /api/v1/meteringtimeseries/consumptionforecast/{contractId}/{start}/{end}/{Day|Week|Month|Year}`
  — `{"items":[{"startTime":...,"sum":...}]}`
- `GET /api/v1/meteringtimeseries/profilecost/monthly/{contractId}/{start}/{end}`
- `GET /api/v1/marketprices/spot/hourly/categorized/FI?start={date}&end={date}`
- `GET /api/v1/marketprices/spot/periodic/FI?start={date}&end={date}&resolution={day|month|pt15m}`
- `GET /api/v1/marketprices/spot/margins` — `{normal:[{vatRate,margin}],eco:[...]}`
- `GET /api/v1/getWeather/{urlEncodedAddress}/{start}/{end}/{PT1H|P1DT}` (address in path = personal data)
- `GET /api/v1/consumption-impact?date={date}&resolution=PT1H`
- CSV export ("Lataa kulutustiedot") is generated client-side; the 15-min variant only re-fetches `/Hour`.

## GET /api/v1/customer — schema (1 active contract shown)
```json
{"oomiId":"OOMI-XXXXXXX","customerType":"Consumer",
 "contact":{"mobilePhone":"<PHONE>","email":"<EMAIL>"},
 "contracts":[{"id":"<CONTRACT_ID>","type":11,"isElectricityContract":true,
   "startDate":"2023-02-09","endDate":null,"isActive":true,
   "meteringPoint":{"gsrn":"<18_DIGIT_GSRN>","meteringPointType":"AG01",
     "address":{"streetName":"<STREET>","buildingNumber":"<N>","stairwell":"A","apartment":"<N>","postalCode":"<POSTAL>","city":"<CITY>","country":"FI"}}}]}
```

## GET .../consumptionrange/{id}/Sales/{d}/{d}/Day — hourly rows (2 of ~24)
```json
{"items":[
 {"startTime":"2026-12-20T22:00:00Z","endTime":"2026-12-20T22:45:00Z","sum":0.392,
  "costWithVat":0.0598,"costWithoutVat":0.0477,
  "costsByType":{"consumption":{"costWithVat":0.0532,"costWithoutVat":0.0424},
                 "basic":{"costWithVat":0.0067,"costWithoutVat":0.0053}},
  "realizedPrice":10.805,"realizedPriceWithVat":13.561},
 {"startTime":"2026-12-21T09:00:00Z","endTime":"2026-12-21T09:45:00Z","sum":0,
  "costWithVat":0.0067,"costWithoutVat":0.0053,"costsByType":{"consumption":{"costWithVat":0,"costWithoutVat":0},"basic":{"costWithVat":0.0067,"costWithoutVat":0.0053}}}],
 "firstAvailable":"2021-03-31T21:00:00Z","lastAvailable":"2026-12-21T08:45:00Z"}
```

## Quirks & implementation notes
- Timestamps are UTC; Helsinki midnight = prior day `22:00:00Z` (winter). `sum` = kWh per interval.
- Hourly rows: `endTime` = `startTime` + 45 min (backend quirk); `sum` covers the full hour (4x15-min).
- Zero-consumption rows omit `realizedPrice`; hourly rows repeat the fixed basic fee per row.
- `firstAvailable`/`lastAvailable` give the metering-data range (null on `Day` requests).
- Bearer-only auth: on 401 re-run the refresh-token grant; persist refresh token + expiry.
  Access tokens are short-lived (5 min) — refresh per polling cycle (repo pattern: 15-min coordinator).
