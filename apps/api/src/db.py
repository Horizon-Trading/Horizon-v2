from supabase import ClientOptions, create_client
from .config import settings

# Bounded so a stalled database request fails fast instead of holding a
# request thread for the client default (120 s).
supabase = create_client(
    settings.supabase_url,
    settings.supabase_secret_key,
    options=ClientOptions(postgrest_client_timeout=settings.database_timeout_seconds),
)
