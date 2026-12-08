"""
The Breedbase databases the chat app offers, and the app's settings from .env.
Each database here appears on the start page, has its own logins (each user's own Breedbase account) and
its own MCP server (MCP_URL_<DB> and MCP_TOKEN_<DB> in .env; see mcp_connection.py).
"""

import os
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(REPO_ROOT / '.env')  # ANTHROPIC_API_KEY, CHAINLIT_AUTH_SECRET, MCP_URL_<DB>, MCP_TOKEN_<DB>, ...

# we can add more databases, as you get along
BREEDBASE_BRAPI_URL = {
  'sweetpotatobase': 'https://sweetpotatobase.org/brapi/v2',
  'yambase': 'https://yambase.org/brapi/v2',
  'cassavabase': 'https://cassavabase.org/brapi/v2',
  'sugarcanebase': 'https://sugarcane.sgn.cornell.edu/brapi/v2',
  'cassbase': 'https://cassbase.org/brapi/v2',
  'musabase': 'https://musabase.org/brapi/v2',
}

# The Breedbase site whose login the chat uses, without /brapi/v2 (e.g. https://sweetpotatobase.org). Set in
# docker-compose.yml; the browser and the chat must be on this site for its login cookie to reach the chat.
BREEDBASE_URL = (os.environ.get('BREEDBASE_URL') or '').rstrip('/')
if not BREEDBASE_URL:
  raise RuntimeError('BREEDBASE_URL is not set: add the Breedbase site address (without /brapi/v2).')


def site_url(base_url: str) -> str:
  """The website of a database, from its BrAPI address."""
  return base_url.split('/brapi/')[0]


def database_for_site(site: str) -> str:
  """the database this deployment serves, from the site the breeder logs in to (BREEDBASE_URL)"""
  site = site.rstrip('/').lower()
  for database, brapi_url in BREEDBASE_BRAPI_URL.items():
    if site_url(brapi_url).lower() == site:
      return database

  known = []
  for url in BREEDBASE_BRAPI_URL.values():
    known.append(site_url(url))

  known = sorted(known)
  raise RuntimeError(f'BREEDBASE_URL {site!r} is not a known Breedbase; known sites: {known}')


DATABASE = database_for_site(BREEDBASE_URL)
