"""Constants for the OmaOomi integration."""

DOMAIN = "oma_oomi"

CONF_METERING_POINT = "metering_point"
CONF_CONTRACT_ID = "contract_id"

KEYCLOAK_BASE = "https://kirjaudu.oomi.fi/auth/realms/Oomi/protocol/openid-connect"
AUTHORIZATION_URL = f"{KEYCLOAK_BASE}/auth"
TOKEN_URL = f"{KEYCLOAK_BASE}/token"
USERINFO_URL = f"{KEYCLOAK_BASE}/userinfo"
CLIENT_ID = "oma-oomi-web"
REDIRECT_URI = "https://omaoomi.fi/callback"
SCOPE = "openid"

API_BASE_URL = "https://api.omaoomi.fi/api/v1"
CUSTOMER_URL = f"{API_BASE_URL}/customer"
CONSUMPTION_RANGE_URL = f"{API_BASE_URL}/meteringtimeseries/consumptionrange"

SIGNAL_UPDATED = f"{DOMAIN}_updated"
CURRENCY = "EUR"
