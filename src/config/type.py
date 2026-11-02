from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class BrapiServerConfig:
  mode: str
  port: int
  name: str
  base_url: str
  authtype: Optional[str] = None
  username: Optional[str] = None
  password: Optional[str] = None
  session_dir_override: Optional[str] = None
  capabilities_override: Optional[Path] = None
  workspace_dir: Path = Path(__file__).parent.parent.parent

  # --- Security of the HTTP endpoint (/mcp and /download) ---------------------------------------------------------
  # Web pages that may call this server, by their Origin header (e.g. 'http://localhost:8010' - this port am using to acces the chatapp for testing).
  # Browsers send Origin with every request a page makes; requests without one (the chat app, Claude Code, mcp-remote) are not affected.
  # Empty = no web page may call it. Blocks DNS-rebinding attacks, which the MCP specification requires servers to
  # prevent. Set with MCP_ALLOWED_ORIGINS (comma-separated).
  allowed_origins: tuple[str, ...] = ()
  # Shared secret every HTTP request must send as 'Authorization: Bearer <token>'. None = not required (local use
  # only). Without it, any program on the machine could use this server and the BrAPI account behind it. Set with
  # MCP_SERVER_TOKEN.
  server_token: Optional[str] = None
  # Results of HTTP sessions are deleted this many hours after the session was last used, so the cache does not grow
  # forever and users' data is not kept longer than needed. Set with MCP_SESSION_HOURS.
  session_hours: float = 24.0

  # @property
  # def workspace_dir(self) -> Path:
  #     return Path(__file__).parent.parent.parent

  @property
  def log_dir(self) -> Path:
    d = self.workspace_dir / 'cache' / self.name / 'logs'
    d.mkdir(parents=True, exist_ok=True)
    return d

  @property
  def sessions_dir(self) -> Path:
    # Only use override if in STDIO mode
    if self.session_dir_override and self.mode.upper() == 'STDIO':
      d = Path(self.session_dir_override) / 'data'
    else:
      d = self.workspace_dir / 'cache' / self.name / 'sessions'
    d.mkdir(parents=True, exist_ok=True)
    return d

  @property
  def downloads_dir(self) -> Path:
    # Only use override if in STDIO mode
    if self.session_dir_override and self.mode.upper() == 'STDIO':
      d = Path(self.session_dir_override) / 'images'
    else:
      d = self.workspace_dir / 'cache' / self.name / 'downloads'
    d.mkdir(parents=True, exist_ok=True)
    return d
