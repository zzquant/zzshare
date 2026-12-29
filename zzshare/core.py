# -*- coding: utf-8 -*-
import math
import os
import time
from datetime import timezone
from email.utils import parsedate_to_datetime

import requests
from typing import Any, Optional, Dict, Callable, List, Tuple, Union

from zzshare.logger import logger


class ApiError(Exception):
    """Base SDK failure with machine-readable HTTP/business status when available."""
    def __init__(self, message, status_code=None, code=None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code


class ApiAuthError(ApiError):
    pass


class ApiRateLimitError(ApiError):
    pass


class ApiParameterError(ApiError, ValueError):
    pass


class ApiHTTPError(ApiError):
    pass


class ApiBusinessError(ApiError):
    pass


class ApiResponseError(ApiError):
    pass


class ApiNetworkError(ApiError):
    pass


class ApiTimeoutError(ApiNetworkError):
    pass


class BaseDataApi:
    def __init__(self, token: str = '', timeout=10, http_url: str = 'https://api.zizizaizai.com', *,
                 max_retries: int = 3, backoff_factor: float = 2, max_backoff: float = 30,
                 total_timeout: Optional[float] = None,
                 retry_statuses=(429, 500, 502, 503, 504), session=None):
        def positive(value, name, zero=False):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or (value < 0 if zero else value <= 0):
                raise ValueError("Invalid " + name)
            return value
        if isinstance(timeout, tuple):
            if len(timeout) != 2:
                raise ValueError("timeout must be a number or (connect, read) tuple")
            self.timeout = tuple(positive(t, "timeout") for t in timeout)
        else:
            self.timeout = positive(timeout, "timeout")
        if isinstance(max_retries, bool) or not isinstance(max_retries, int) or max_retries < 0:
            raise ValueError("max_retries must be a non-negative integer")
        self.max_retries = max_retries
        self.backoff_factor = positive(backoff_factor, "backoff_factor", zero=True)
        self.max_backoff = positive(max_backoff, "max_backoff", zero=True)
        self.total_timeout = None if total_timeout is None else positive(total_timeout, "total_timeout")
        self.retry_statuses = frozenset(retry_statuses)
        if any(isinstance(s, bool) or not isinstance(s, int) or (s != 429 and not 500 <= s <= 599) for s in self.retry_statuses):
            raise ValueError("retry_statuses supports only 429 and 5xx statuses")
        self.token = token or os.environ.get('ZZSHARE_TOKEN', '') or 'anonymous'
        self.http_url = http_url.rstrip('/')
        self.headers = {'sdk-key': self.token}
        self._session = session if session is not None else requests.Session()
        self._owns_session = session is None
        self._closed = False
        self.request_stats = {"requests": 0, "attempts": 0, "elapsed_seconds": 0.0, "retry_after": None}
        self._register_shortcuts()

    def close(self):
        if not self._closed:
            self._closed = True
            if self._owns_session:
                self._session.close()

    def __enter__(self):
        if self._closed:
            raise ApiNetworkError("Client is closed")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    # ====================== 快捷映射表 ======================
    # 格式：(路径模板, [路径/必填参数名列表], 可选的后处理函数)
    # - 路径模板支持 {xxx} 占位符，会从 kwargs 中 pop 对应参数并替换
    # - param_names 中的参数会被优先用于路径替换，剩下的作为 query 参数
    # - post_process: 可选 callable，接收原始 data（dict 或 None），返回处理后的结果
    #   - 如果 post_process 返回 None，方法也会返回 None
    #   - 示例：过滤、排序、转换格式、添加默认值、异常处理等
    SHORTCUTS = {}

    def _register_shortcuts(self):
        """根据 SHORTCUTS 表动态生成方法"""
        for name, entry in self.SHORTCUTS.items():
            # 支持旧的三元组或新的四元组
            if len(entry) == 3:
                path_template, param_names, post_process = entry
                description = f"快捷调用：{path_template}"
            else:
                path_template, param_names, post_process, description = entry

            def make_method(
                    template: str = path_template,
                    params_list: List[str] = param_names,
                    processor: Optional[Callable[[Optional[Dict]], Any]] = post_process,
                    desc: str = description
            ):
                def shortcut_method(*args, **kwargs) -> Any:
                    # 将 positional arguments 映射到 params_list
                    for i, val in enumerate(args):
                        if i < len(params_list):
                            kwargs[params_list[i]] = val

                    path = template
                    # 先处理路径参数：从 kwargs 中 pop 并替换 {xxx}
                    for param in params_list:
                        placeholder = f"{{{param}}}"
                        if placeholder in path:
                            if param not in kwargs:
                                raise ValueError(f"缺少路径参数 '{param}' for {name}")
                            value = kwargs.pop(param)
                            path = path.replace(placeholder, str(value))

                    # 剩下的 kwargs 作为 query 参数
                    data = self._query(path.lstrip('/'), params=kwargs)

                    # 后处理（如果定义了）
                    if processor:
                        return processor(data)
                    return data

                # 绑定方法名和文档
                shortcut_method.__name__ = name
                shortcut_method.__doc__ = (
                    f"{desc}\n\n"
                    f"API路径：{template}\n"
                    f"参数：{', '.join(params_list)}（路径参数会自动替换）\n"
                )
                setattr(self, name, shortcut_method)

            make_method()

    def _request_with_retry(self, url: str, params: Optional[Dict] = None,
                            max_retries: Optional[int] = None,
                            headers: Optional[Dict[str, str]] = None) -> requests.Response:
        started = time.monotonic()
        self.request_stats["requests"] += 1
        try:
            return self._request_with_retry_impl(url, params, max_retries, headers=headers)
        finally:
            self.request_stats["elapsed_seconds"] += max(0.0, time.monotonic() - started)

    def _request_with_retry_impl(self, url: str, params: Optional[Dict] = None,
                            max_retries: Optional[int] = None,
                            headers: Optional[Dict[str, str]] = None) -> requests.Response:
        if self._closed:
            raise ApiNetworkError("Client is closed; create a new API client")
        retries = self.max_retries if max_retries is None else max_retries
        if isinstance(retries, bool) or not isinstance(retries, int) or retries < 0:
            raise ValueError("max_retries must be a non-negative integer")
        started = time.monotonic()
        for attempt in range(retries + 1):
            remaining = None if self.total_timeout is None else self.total_timeout - (time.monotonic() - started)
            if remaining is not None and remaining <= 0:
                raise ApiTimeoutError("Request exceeded total_timeout")
            timeout = self.timeout
            if remaining is not None:
                timeout = tuple(min(t, remaining) for t in timeout) if isinstance(timeout, tuple) else min(timeout, remaining)
            response = None
            failure = None
            try:
                self.request_stats["attempts"] += 1
                req_headers = {**self.headers, **headers} if headers else self.headers
                response = self._session.get(url, params=params, headers=req_headers, timeout=timeout)
            except requests.exceptions.SSLError as exc:
                raise ApiNetworkError("TLS verification failed") from exc
            except (requests.Timeout, requests.ConnectionError) as exc:
                failure = exc
            except requests.RequestException as exc:
                raise ApiNetworkError("Request could not be sent") from exc
            if self.total_timeout is not None and time.monotonic() - started >= self.total_timeout:
                if response is not None:
                    response.close()
                raise ApiTimeoutError("Request exceeded total_timeout") from failure
            if response is not None:
                self.request_stats["retry_after"] = response.headers.get("Retry-After")
            if failure is None and response.status_code not in self.retry_statuses:
                return response
            if attempt == retries:
                if failure is not None:
                    error = ApiTimeoutError if isinstance(failure, requests.Timeout) else ApiNetworkError
                    raise error("Request failed after {} attempt(s)".format(attempt + 1)) from failure
                return response
            delay = min(self.max_backoff, self.backoff_factor * (2 ** min(attempt, 30)))
            if response is not None:
                retry_after = response.headers.get("Retry-After")
                if retry_after:
                    try:
                        parsed = float(retry_after)
                        if not math.isfinite(parsed) or parsed < 0:
                            raise ValueError("Invalid Retry-After")
                        delay = parsed
                    except (ValueError, TypeError):
                        try:
                            retry_date = parsedate_to_datetime(retry_after)
                            if retry_date.tzinfo is None:
                                retry_date = retry_date.replace(tzinfo=timezone.utc)
                            delay = max(0.0, retry_date.timestamp() - time.time())
                        except (ValueError, TypeError, OverflowError):
                            pass
                    if delay > self.max_backoff:
                        return response  # Do not retry before the server permits it.
            remaining = None if self.total_timeout is None else self.total_timeout - (time.monotonic() - started)
            if remaining is not None and delay >= remaining:
                if response is not None:
                    response.close()
                raise ApiTimeoutError("Retry wait would exceed total_timeout") from failure
            if response is not None:
                response.close()
            logger.warning("Temporary request failure; retry %s/%s after %.1fs", attempt + 1, retries, delay)
            time.sleep(delay)
        raise AssertionError("Unreachable retry state")

    def _decode_response(self, response: requests.Response, allow_raw: bool = False) -> Any:
        status = response.status_code
        try:
            body = response.json()
        except ValueError as exc:
            if status == 200:
                raise ApiResponseError("Server returned invalid JSON", status_code=status) from exc
            body = {}
        detail = str(body.get("detail") or body.get("message") or body.get("msg") or "HTTP {}".format(status)) if isinstance(body, dict) else "HTTP {}".format(status)
        detail = detail[:500]
        if status == 401:
            raise ApiAuthError(detail, status_code=status)
        if status == 429:
            raise ApiRateLimitError(detail, status_code=status)
        if status in (400, 422):
            raise ApiParameterError(detail, status_code=status)
        if status != 200:
            raise ApiHTTPError(detail, status_code=status)
        if isinstance(body, dict) and "code" in body:
            if body["code"] not in (200, 20000):
                raise ApiBusinessError(detail, status_code=status, code=body["code"])
            if "data" not in body:
                raise ApiResponseError("Successful response is missing data", status_code=status)
            return body["data"]
        if allow_raw and (isinstance(body, list) or (isinstance(body, dict) and any(k in body for k in ("data", "list", "x")))):
            return body.get("data", body) if isinstance(body, dict) else body
        raise ApiResponseError("Unexpected API response envelope", status_code=status)

    def _query(self, path: str, params: Optional[Dict] = None) -> Any:
        response = self._request_with_retry("{}/{}".format(self.http_url, path.lstrip("/")), params=params or {})
        try:
            return self._decode_response(response)
        finally:
            response.close()

    def query(self, api_name: str, params: Optional[Dict] = None) -> Any:
        return self._query(api_name, params)
