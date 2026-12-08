"""Persistent session management"""

from fastmcp import Context
from pathlib import Path
from typing import Dict, Optional
import json
import shutil
import time
from datetime import datetime, timedelta
from mcp_server.session.result_cache import ResultCache


class SessionAccessError(PermissionError):
  """A tool asked for results of a session that is not the caller's own (strict mode)."""


class SessionManager:
  """
  Manages sessions with disk persistence.
  Sessions survive server restarts.

  strict=True is for servers reached over HTTP, where several users (e.g. everyone using the chat app) share one
  server: a caller only ever gets its own MCP session's results, and sessions expire after max_age_hours.
  strict=False keeps the original behaviour for stdio (one local user, e.g. Claude Code), where reopening an earlier
  session by its ID is useful and harmless.
  """

  EXPIRY_CHECK_SECONDS = 600  # look for expired sessions at most every 10 minutes

  def __init__(self, base_cache_dir: Path, strict: bool = False, max_age_hours: Optional[float] = None):
    self.base_cache_dir = base_cache_dir
    self.base_cache_dir.mkdir(parents=True, exist_ok=True)

    self.registry_file = base_cache_dir / 'sessions.json'
    self.caches: Dict[str, ResultCache] = {}
    self.strict = strict
    self.max_age_hours = max_age_hours
    self._last_expiry_check = 0.0

    self._load_registry()

  def _load_registry(self):
    """Load session registry from disk"""
    if self.registry_file.exists():
      with open(self.registry_file, 'r') as f:
        self.registry = json.load(f)
    else:
      self.registry = {}

  def _save_registry(self):
    """Persist session registry to disk"""
    with open(self.registry_file, 'w') as f:
      json.dump(self.registry, f, indent=2)

  def get_or_create_session(
    self, session_id: Optional[str] = None, context: Optional[Context] = None
  ) -> tuple[ResultCache, str]:
    """
    Get or create a session.
    Returns (cache, session_id)

    Session lookup order (not strict, i.e. stdio):
    1. Explicit session_id parameter
    2. MCP context session_id
    3. Create new session

    Strict (HTTP, shared by several users): always the MCP context's own session. The tools' session_id argument is
    filled in by the model, so trusting it would let one user's conversation read another user's results (for
    example by passing an ID seen in a download link, or when misled by text in the data it reads).
    """
    if self.strict:
      self.expire_old_sessions()
      own = getattr(context, 'session_id', None) if context else None
      if not own:
        raise SessionAccessError('No MCP session: results can only be used within an MCP session.')
      if session_id and session_id != own:
        # Refuse instead of silently switching, so the model learns it cannot reach other sessions
        raise SessionAccessError(
          f"Session {session_id!r} is not this conversation's session; only this session's results can be used."
        )
      final_session_id = own
    # Determine session ID
    elif session_id:
      final_session_id = session_id
    elif context and hasattr(context, 'session_id'):
      final_session_id = context.session_id
    else:
      # Create new session
      import uuid

      final_session_id = str(uuid.uuid4())[:8]

    # Check if session exists in registry
    if final_session_id not in self.registry:
      # Create new session entry
      self.registry[final_session_id] = {
        'created_at': datetime.now().isoformat(),
        'last_accessed': datetime.now().isoformat(),
        'cache_dir': str(self.base_cache_dir / final_session_id),
      }
      self._save_registry()
    else:
      # Update last accessed time
      self.registry[final_session_id]['last_accessed'] = datetime.now().isoformat()
      self._save_registry()

    # Get or create cache instance
    if final_session_id not in self.caches:
      cache_dir = Path(self.registry[final_session_id]['cache_dir'])
      self.caches[final_session_id] = ResultCache(cache_dir)

    return self.caches[final_session_id], final_session_id

  def get_session_info(self, session_id: str) -> Optional[Dict]:
    """Get session metadata"""
    return self.registry.get(session_id)

  def list_sessions(self) -> Dict[str, Dict]:
    """List all sessions"""
    return self.registry

  def session_exists(self, session_id: str) -> bool:
    """Check if session exists"""
    return session_id in self.registry

  def expire_old_sessions(self, now: Optional[datetime] = None) -> list[str]:
    """Delete sessions (registry entry, memory cache and files on disk) not used for max_age_hours.

    Only in strict mode and at most every EXPIRY_CHECK_SECONDS, unless `now` is given (tests). Returns the IDs
    removed. Only folders inside base_cache_dir are ever deleted."""
    if not self.strict or not self.max_age_hours:
      return []
    if now is None:
      if time.monotonic() - self._last_expiry_check < self.EXPIRY_CHECK_SECONDS:
        return []
      self._last_expiry_check = time.monotonic()
      now = datetime.now()
    cutoff = now - timedelta(hours=self.max_age_hours)
    expired = []
    for sid, info in list(self.registry.items()):
      try:
        last = datetime.fromisoformat(info.get('last_accessed') or info.get('created_at'))
      except (TypeError, ValueError):
        continue  # unreadable time: keep the session rather than guess
      if last >= cutoff:
        continue
      folder = Path(info.get('cache_dir', ''))
      if folder.is_dir() and folder.resolve().is_relative_to(self.base_cache_dir.resolve()):
        shutil.rmtree(folder, ignore_errors=True)
      self.registry.pop(sid, None)
      self.caches.pop(sid, None)
      expired.append(sid)
    if expired:
      self._save_registry()
    return expired
