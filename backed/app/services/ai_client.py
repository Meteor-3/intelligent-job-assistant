import json
from typing import Any, AsyncGenerator, Dict, List, Optional

import httpx

from app.core.config import Settings, get_settings
from app.core.logger import setup_logger


logger = setup_logger(__name__)

_shared_client: Optional[httpx.AsyncClient] = None
_shared_sync_client: Optional[httpx.Client] = None
_CLIENT_TIMEOUT = httpx.Timeout(60.0)
_CLIENT_LIMITS = httpx.Limits(
    max_connections=100,
    max_keepalive_connections=20,
    keepalive_expiry=30.0,
)


def _get_shared_client() -> httpx.AsyncClient:
    global _shared_client
    if _shared_client is None:
        _shared_client = httpx.AsyncClient(
            timeout=_CLIENT_TIMEOUT,
            limits=_CLIENT_LIMITS,
        )
    return _shared_client


def _get_shared_sync_client() -> httpx.Client:
    """Get or create the shared synchronous HTTP client (thread-safe)."""
    global _shared_sync_client
    if _shared_sync_client is None:
        _shared_sync_client = httpx.Client(
            timeout=_CLIENT_TIMEOUT,
            limits=_CLIENT_LIMITS,
        )
    return _shared_sync_client


def close_sync_client() -> None:
    """Close the shared synchronous HTTP client."""
    global _shared_sync_client
    if _shared_sync_client is not None:
        _shared_sync_client.close()
        _shared_sync_client = None
        logger.info("AIClient shared sync HTTP client closed")


async def close_ai_client() -> None:
    global _shared_client
    if _shared_client is not None:
        await _shared_client.aclose()
        _shared_client = None
        logger.info("AIClient shared HTTP client closed")


class AIClient:
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()

    @property
    def client(self) -> httpx.AsyncClient:
        return _get_shared_client()

    # ── configuration helpers ──

    def _has_fallback(self) -> bool:
        """Check if fallback (Bailian) config is available."""
        return bool(self.settings.FALLBACK_API_KEY and self.settings.FALLBACK_API_URL)

    @staticmethod
    def _is_retryable(exc: Exception) -> bool:
        """Whether the error is worth retrying with fallback.

        Retryable:  network error (timeout, connection refused, DNS failure, etc.),
                    rate limit (429), server error (5xx).
        Not retryable: client errors like 400/403/422 (param problem).
        Retryable:    401 (key invalid, fallback uses different key), 402 (余额不足),
                       429 (rate limit), 5xx (server error).
        """
        # Network-level errors: connection refused, timeout, DNS failure, etc.
        if isinstance(exc, httpx.RequestError):
            return True
        # HTTP-level server/rate-limit errors
        if isinstance(exc, httpx.HTTPStatusError):
            status = exc.response.status_code
            return status in (401, 402, 429) or status >= 500
        return False

    def _headers(self, api_key: Optional[str] = None) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {api_key or self.settings.DEEPSEEK_API_KEY}",
            "Content-Type": "application/json",
        }

    def _payload(
        self,
        messages: List[Dict[str, str]],
        *,
        stream: bool,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        response_format: Optional[Dict[str, Any]] = None,
        model: Optional[str] = None,
        is_fallback: bool = False,
    ) -> Dict[str, Any]:
        payload = {
            "model": model or self.settings.DEEPSEEK_MODEL,
            "messages": messages,
            "stream": stream,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format is not None:
            payload["response_format"] = response_format
        # 百炼链路：统一关闭 thinking（活跃调用全部带 response_format）
        if is_fallback:
            payload["enable_thinking"] = False
        return payload

    # ── low-level request helpers (no fallback) ──

    async def _do_request(
        self,
        api_key: str,
        api_url: str,
        model: str,
        messages: List[Dict[str, str]],
        *,
        temperature: float,
        max_tokens: int,
        response_format: Optional[Dict[str, Any]] = None,
        is_fallback: bool = False,
    ) -> Dict[str, Any]:
        """Execute one HTTP POST and return parsed JSON."""
        response = await self.client.post(
            api_url,
            headers=self._headers(api_key),
            json=self._payload(
                messages,
                stream=False,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
                model=model,
                is_fallback=is_fallback,
            ),
        )
        response.raise_for_status()
        return response.json()

    def _do_request_sync(
        self,
        api_key: str,
        api_url: str,
        model: str,
        messages: List[Dict[str, str]],
        *,
        temperature: float,
        max_tokens: int,
        response_format: Optional[Dict[str, Any]] = None,
        is_fallback: bool = False,
    ) -> Dict[str, Any]:
        """Synchronous version of _do_request."""
        client = _get_shared_sync_client()
        response = client.post(
            api_url,
            headers=self._headers(api_key),
            json=self._payload(
                messages,
                stream=False,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
                model=model,
                is_fallback=is_fallback,
            ),
        )
        response.raise_for_status()
        return response.json()

    # ── high-level request helpers (with fallback) ──

    async def _request_json(
        self,
        messages: List[Dict[str, str]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Try primary, retry with fallback on retryable errors."""
        try:
            return await self._do_request(
                self.settings.DEEPSEEK_API_KEY,
                self.settings.DEEPSEEK_API_URL,
                self.settings.DEEPSEEK_MODEL,
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
            )
        except Exception as exc:
            if not self._has_fallback() or not self._is_retryable(exc):
                raise
            logger.warning(
                "⚡ Primary API failed, retrying with Bailian fallback "
                "| exc_type=%s | exc_repr=%r",
                type(exc).__name__, exc,
            )
            return await self._do_request(
                self.settings.FALLBACK_API_KEY,
                self.settings.FALLBACK_API_URL,
                self.settings.FALLBACK_MODEL,
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
                is_fallback=True,
            )

    def _request_json_sync(
        self,
        messages: List[Dict[str, str]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Synchronous version of _request_json (with fallback)."""
        try:
            return self._do_request_sync(
                self.settings.DEEPSEEK_API_KEY,
                self.settings.DEEPSEEK_API_URL,
                self.settings.DEEPSEEK_MODEL,
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
            )
        except Exception as exc:
            if not self._has_fallback() or not self._is_retryable(exc):
                raise
            logger.warning(
                "⚡ Primary API failed (sync), retrying with Bailian fallback "
                "| exc_type=%s | exc_repr=%r",
                type(exc).__name__, exc,
            )
            return self._do_request_sync(
                self.settings.FALLBACK_API_KEY,
                self.settings.FALLBACK_API_URL,
                self.settings.FALLBACK_MODEL,
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
                is_fallback=True,
            )

    async def chat(
        self,
        messages: List[Dict[str, str]],
        *,
        stream: bool = True,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> AsyncGenerator[str, None]:
        """Streaming chat (仅主链路，不实现 fallback）。

        NOTE: 该方法唯一调用方 resume_generator_service 已弃用，
        前端无入口，保留代码仅供后续参考。因此不实现 fallback 逻辑。
        """
        if not self.settings.DEEPSEEK_API_KEY:
            logger.error("DEEPSEEK_API_KEY not configured")
            yield "【错误】DeepSeek API Key 未配置，请检查环境变量或 .env 文件"
            return

        try:
            async with self.client.stream(
                "POST",
                self.settings.DEEPSEEK_API_URL,
                headers=self._headers(),
                json=self._payload(
                    messages,
                    stream=stream,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    response_format=response_format,
                ),
            ) as response:
                    if response.status_code != 200:
                        error_text = await response.aread()
                        logger.error(
                            f"DeepSeek API error: {response.status_code} - {error_text}"
                        )
                        yield "【错误】AI服务调用失败，请稍后重试"
                        return

                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data = line[6:]
                            if data == "[DONE]":
                                break

                            try:
                                chunk = json.loads(data)
                                delta = chunk.get("choices", [{}])[0].get("delta", {})
                                content = delta.get("content", "")
                                if content:
                                    yield content
                            except json.JSONDecodeError:
                                continue

        except httpx.TimeoutException:
            logger.error("DeepSeek API timeout")
            yield "【错误】AI服务响应超时，请稍后重试"
        except Exception as exc:
            logger.error(f"DeepSeek API error: {exc}")
            yield f"【错误】AI服务调用异常: {str(exc)}"

    async def chat_sync(
        self,
        messages: List[Dict[str, str]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> str:
        if not self.settings.DEEPSEEK_API_KEY:
            logger.error("DEEPSEEK_API_KEY not configured")
            return "【错误】DeepSeek API Key 未配置，请检查环境变量或 .env 文件"

        try:
            payload = await self._request_json(
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
            )
            return payload.get("choices", [{}])[0].get("message", {}).get("content", "")
        except httpx.TimeoutException:
            logger.error(
                "DeepSeek API timeout | api_url=%s | model=%s | max_tokens=%s | temperature=%s",
                self.settings.DEEPSEEK_API_URL,
                self.settings.DEEPSEEK_MODEL,
                max_tokens,
                temperature,
                exc_info=True,
            )
            return "【错误】AI服务响应超时，请稍后重试"
        except Exception as exc:
            logger.error(
                "DeepSeek API error | exc_type=%s | exc_repr=%r | api_url=%s | model=%s",
                type(exc).__name__,
                exc,
                self.settings.DEEPSEEK_API_URL,
                self.settings.DEEPSEEK_MODEL,
                exc_info=True,
            )
            return f"【错误】AI服务调用异常: {str(exc)}"

    def chat_sync_httpx(
        self,
        messages: List[Dict[str, str]],
        *,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Synchronous DeepSeek API call using httpx.Client.

        Designed for sync contexts (e.g. background threads) where asyncio cannot be used.

        NOTE: Unlike chat_sync() which returns error strings, this method
        **raises exceptions** on failure (httpx.TimeoutException, RuntimeError, etc.).
        Callers should use try/except to handle errors.

        Args:
            messages: Chat messages (same format as chat_sync()).
            temperature: Sampling temperature (default 0.7).
            max_tokens: Maximum tokens in response (default 2000).
            response_format: Optional response format, e.g. {"type": "json_object"}.

        Returns:
            The response content string.

        Raises:
            RuntimeError: If DEEPSEEK_API_KEY is not configured.
            httpx.TimeoutException: On request timeout.
            httpx.HTTPStatusError: On non-2xx response.
            Exception: On other API errors.
        """
        if not self.settings.DEEPSEEK_API_KEY:
            logger.error("DEEPSEEK_API_KEY not configured")
            raise RuntimeError("DEEPSEEK_API_KEY not configured，请检查环境变量或 .env 文件")

        try:
            payload = self._request_json_sync(
                messages,
                temperature=temperature,
                max_tokens=max_tokens,
                response_format=response_format,
            )
            return payload.get("choices", [{}])[0].get("message", {}).get("content", "")
        except httpx.TimeoutException:
            logger.error(
                "DeepSeek API timeout | api_url=%s | model=%s | max_tokens=%s | temperature=%s",
                self.settings.DEEPSEEK_API_URL,
                self.settings.DEEPSEEK_MODEL,
                max_tokens,
                temperature,
                exc_info=True,
            )
            raise
        except Exception as exc:
            logger.error(
                "DeepSeek API error | exc_type=%s | exc_repr=%r | api_url=%s | model=%s",
                type(exc).__name__,
                exc,
                self.settings.DEEPSEEK_API_URL,
                self.settings.DEEPSEEK_MODEL,
                exc_info=True,
            )
            raise

    async def is_available(self) -> bool:
        """Check if AI service is available (primary or fallback)."""
        if not self.settings.DEEPSEEK_API_KEY:
            return False

        # 先探测主链路
        try:
            payload = await self._do_request(
                self.settings.DEEPSEEK_API_KEY,
                self.settings.DEEPSEEK_API_URL,
                self.settings.DEEPSEEK_MODEL,
                [{"role": "user", "content": "ping"}],
                temperature=0.0,
                max_tokens=5,
            )
            if bool(payload.get("choices")):
                return True
        except Exception:
            pass

        # 主链路不可用时探测备份链路
        if self._has_fallback():
            try:
                payload = await self._do_request(
                    self.settings.FALLBACK_API_KEY,
                    self.settings.FALLBACK_API_URL,
                    self.settings.FALLBACK_MODEL,
                    [{"role": "user", "content": "ping"}],
                    temperature=0.0,
                    max_tokens=5,
                    is_fallback=True,
                )
                return bool(payload.get("choices"))
            except Exception:
                pass

        return False
