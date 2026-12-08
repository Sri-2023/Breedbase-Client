"""Which Breedbase access a tool call uses, decided per request (Option A: each user's own Breedbase login).

Over HTTP the server is shared by several users (e.g. everyone using the chat app), so it must not act with one
fixed account for all of them:

  HTTP request with header X-Breedbase-Token   -> that user's own token: their permissions, their private data,
                                                  their name in Breedbase's records
  HTTP request without it (e.g. chat guests)   -> public access only
  stdio (Claude Code/Desktop on one machine)    -> the account configured for this server, as before

The configured account (BRAPI_USERNAME/BRAPI_PASSWORD) is therefore never reachable over the network.

Breedbase does not reject an invalid or expired token: it answers with public data. The server cannot tell, so the
caller (the chat app) tracks when a user's token expires and asks the user to log in again before it does.
"""

import hashlib
import threading
from collections import OrderedDict
from dataclasses import replace

from fastmcp.server.dependencies import get_http_headers

from client.client import BrapiClient
from config.type import BrapiServerConfig

TOKEN_HEADER = 'x-breedbase-token'  # header names are compared in lower case
MAX_USER_CLIENTS = 256  # clients kept for reuse (their connections); the least recently used ones are dropped


class RequestScopedClient:
  """Stands in for a BrapiClient in the tools and forwards every use to the client for the current request.

  The tools were written for one client created at startup; this keeps them unchanged.
  """

  def __init__(self, config: BrapiServerConfig, over_http: bool, startup_client: BrapiClient | None = None):
    self._config = config
    self._over_http = over_http
    self._startup_client = startup_client  # the configured account; only used for stdio
    # Public access: same server, no account. Built without logging in, whatever the config says.
    self._public = BrapiClient(replace(config, authtype=None, username=None, password=None))
    self._user_clients: OrderedDict[str, BrapiClient] = OrderedDict()
    self._lock = threading.Lock()

  def current(self) -> BrapiClient:
    """The client for the request being handled now."""
    if not self._over_http:
      return self._startup_client or self._public
    token = get_http_headers().get(TOKEN_HEADER, '').strip()
    return self._user_client(token) if token else self._public

  def _user_client(self, token: str) -> BrapiClient:
    # Kept under a hash of the token, so the dictionary itself holds no usable tokens as keys
    key = hashlib.sha256(token.encode()).hexdigest()
    with self._lock:
      client = self._user_clients.get(key)
      if client is None:
        client = BrapiClient(replace(self._config, authtype=None, username=None, password=None))
        # The same header the SGN login would add: Breedbase reads the user's access from it
        client.session.headers['Authorization'] = f'Bearer {token}'
        self._user_clients[key] = client
        if len(self._user_clients) > MAX_USER_CLIENTS:
          self._user_clients.popitem(last=False)
      else:
        self._user_clients.move_to_end(key)
      return client

  def __getattr__(self, name):
    # Anything the tools use (_get, _post, download_file, base_url, ...) comes from the current request's client
    return getattr(self.current(), name)
