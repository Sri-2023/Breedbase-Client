from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pathlib import Path
import hmac
import mimetypes
from config.type import BrapiServerConfig
from mcp_server.mcp_server import BrapiMcpServer


class BrapiMcpHttpServer:
  _instance = None

  def __init__(self, config: BrapiServerConfig):
    if hasattr(self, '_initialized') and self._initialized:
      return
    self.config = config
    # strict_sessions: requests over HTTP can come from several users (e.g. the chat app's users), so each caller
    # only reaches its own session's results. The stdio instance in main.py (one local user) is not strict.
    self.mcp_base = BrapiMcpServer(config, strict_sessions=True)
    self.mcp_app = self.mcp_base.create_server().http_app(path='/mcp')

    self.app = FastAPI(title='BrAPI MCP Server', lifespan=self.mcp_app.lifespan)
    self._setup_security()
    self._setup_routes()
    self.app.mount('/', self.mcp_app)
    self._initialized = True

  def _setup_security(self):
    """Checks on every request to /mcp and /download, before it reaches the MCP server or a file.

    1. Origin: browsers send an Origin header with every request a web page makes. Without this check, any web page
       opened on this machine could call http://localhost:<port>/mcp and use the BrAPI account behind this server
       (DNS rebinding; the MCP specification requires servers to validate Origin). Requests without Origin (the chat
       app, Claude Code, mcp-remote) pass; requests from origins not in MCP_ALLOWED_ORIGINS are refused with 403.
    2. Bearer token: if MCP_SERVER_TOKEN is set, every request must send 'Authorization: Bearer <token>', so only
       programs given the token (the chat app, configured Claude Code) can use this server; others get 401.

    /health stays open so Docker can check the server is up; it returns no data.
    """
    allowed_origins = set(self.config.allowed_origins)
    expected = f'Bearer {self.config.server_token}'.encode() if self.config.server_token else None

    @self.app.middleware('http')
    async def check_origin_and_token(request: Request, call_next):
      if request.url.path == '/health':
        return await call_next(request)

      origin = request.headers.get('origin')
      if origin is not None and origin not in allowed_origins:
        return JSONResponse({'error': f'Origin {origin!r} is not allowed to use this server.'}, status_code=403)

      if expected is not None:
        given = request.headers.get('authorization', '').encode()
        if not hmac.compare_digest(given, expected):  # constant time: no hints from response times
          return JSONResponse(
            {'error': 'Missing or invalid bearer token.'},
            status_code=401,
            headers={'WWW-Authenticate': 'Bearer'},
          )
      return await call_next(request)

  def _setup_routes(self):
    """Setup HTTP routes for file downloads"""

    @self.app.get('/health')
    async def health():
      return {'status': 'ok'}

    @self.app.get('/download/{session_id}/{result_id}')
    async def download_result(session_id: str, result_id: str):
      """
      Download a cached result file.

      URL: http://localhost:8000/download/{session_id}/{result_id}
      """
      # Get cache for session
      caches = self.mcp_base.session_manager.caches
      if session_id not in caches:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")

      cache = caches[session_id]
      info = cache.get_result_info(result_id)

      if not info:
        raise HTTPException(status_code=404, detail=f"Result '{result_id}' not found")

      file_path = Path(info['file_path'])

      if not file_path.exists():
        raise HTTPException(status_code=404, detail='File not found on disk')

      # Determine MIME type
      mime_type = mimetypes.guess_type(file_path)[0] or 'application/octet-stream'

      # Return file for download
      return FileResponse(
        path=file_path,
        media_type=mime_type,
        filename=f'{result_id}.{info["format"]}',
        headers={'Content-Disposition': f'attachment; filename={result_id}.{info["format"]}'},
      )

  @classmethod
  def create_server(cls, config: BrapiServerConfig):
    if cls._instance is None:
      cls._instance = cls(config)
    return cls._instance
