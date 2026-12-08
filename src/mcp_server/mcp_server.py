from fastmcp import FastMCP, Context
from typing import Optional

from config.type import BrapiServerConfig
from client.client import BrapiClient
from client.capabilities.capability_builder import CapabilityBuilder
from mcp_server.request_client import RequestScopedClient
from mcp_server.session.session_manager import SessionManager
from mcp_server.session.result_cache import ResultCache
from mcp_server.tools.generic.tools import (
  register_discovery_tools,
  register_generic_tools,
)
from mcp_server.tools.file_handling.images import register_image_tools
from mcp_server.tools.file_handling.result_cache import register_result_cache_tools


class BrapiMcpServer:
  def __init__(self, config: BrapiServerConfig, strict_sessions: bool = False):
    """strict_sessions=True for the instance served over HTTP (shared by several users): each caller only reaches
    its own session's results, and sessions expire after config.session_hours. See SessionManager."""
    self.config = config
    self.strict_sessions = strict_sessions
    self.session_manager = SessionManager(
      config.sessions_dir,
      strict=strict_sessions,
      max_age_hours=config.session_hours if strict_sessions else None,
    )

  def get_session_cache(
    self,
    context: Optional[Context] = None,
    session_id: Optional[str] = None,
  ) -> tuple[ResultCache, str]:
    """
    Get cache for session. Survives server restarts.
    """
    return self.session_manager.get_or_create_session(session_id, context)

  def create_server(self) -> FastMCP:
    if self.strict_sessions:
      # Served over HTTP to several users (Option A): each request uses the caller's own Breedbase token, or public
      # access without one. The configured account is not logged in at all, so it can never be used over HTTP.
      client = RequestScopedClient(self.config, over_http=True)
    else:
      # stdio: one local user (Claude Code/Desktop), using the account configured for this server, as before
      client = BrapiClient(self.config)
    server_name = self.config.name
    capabilities = CapabilityBuilder.from_server(client, server_name)

    server = FastMCP(server_name)

    register_discovery_tools(server, capabilities)
    register_generic_tools(server, client, capabilities, self.get_session_cache)
    register_image_tools(server, client, capabilities, self.config)
    register_result_cache_tools(server, self.get_session_cache, self.config)

    return server
