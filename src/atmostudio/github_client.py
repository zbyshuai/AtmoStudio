# -*- coding: utf-8 -*-
"""GitHub Releases API client with connection pooling, ETag cache, and multi-threaded Range downloads."""

from __future__ import annotations

import json
import re
import threading
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

import requests
from requests.adapters import HTTPAdapter

from atmostudio import APP_NAME, APP_VERSION
from atmostudio.app_config import DEFAULT_REPOS, RELEASES_CACHE_FILE, RUNTIME_CACHE_DIR, ensure_runtime_dirs, get_hekate_source

USER_AGENT = f"{APP_NAME}/{APP_VERSION} (Windows)"
REQUEST_TIMEOUT = 15
DOWNLOAD_TIMEOUT = 30
CHUNK_SIZE = 262144  # 256 KB
RANGE_THRESHOLD_BYTES = 2 * 1024 * 1024  # 2 MB
RANGE_WORKERS = 4

_session_lock = threading.Lock()
_sessions: dict[str, requests.Session] = {}


def _get_session(http_proxy: str = "") -> requests.Session:
    """Return a thread-safe pooled requests.Session keyed by proxy setting."""
    proxy_key = (http_proxy or "").strip()
    with _session_lock:
        if proxy_key in _sessions:
            return _sessions[proxy_key]
        sess = requests.Session()
        adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16)
        sess.mount("https://", adapter)
        sess.mount("http://", adapter)
        sess.headers.update({"User-Agent": USER_AGENT})
        if proxy_key:
            sess.proxies.update({"http": proxy_key, "https": proxy_key})
        _sessions[proxy_key] = sess
        return sess


@dataclass
class ReleaseAsset:
    """Represents a downloadable file from a GitHub release."""

    name: str
    download_url: str
    size: int


@dataclass
class ReleaseInfo:
    """Represents metadata for a GitHub release."""

    key: str
    display_name: str
    repo: str
    tag_name: str
    published_at: str
    html_url: str
    main_asset: Optional[ReleaseAsset] = None
    extra_asset: Optional[ReleaseAsset] = None
    notes: str = ""
    raw_assets: list[ReleaseAsset] = field(default_factory=list)
    etag: str = ""
    from_cache: bool = False
    via_web_fallback: bool = False


def _asset_to_dict(asset: Optional[ReleaseAsset]) -> Optional[dict]:
    return asdict(asset) if asset else None


def _dict_to_asset(data: Optional[dict]) -> Optional[ReleaseAsset]:
    if not isinstance(data, dict):
        return None
    return ReleaseAsset(
        name=str(data.get("name", "")),
        download_url=str(data.get("download_url", "")),
        size=int(data.get("size", 0)),
    )


def _release_to_dict(info: ReleaseInfo) -> dict:
    return {
        "key": info.key,
        "display_name": info.display_name,
        "repo": info.repo,
        "tag_name": info.tag_name,
        "published_at": info.published_at,
        "html_url": info.html_url,
        "main_asset": _asset_to_dict(info.main_asset),
        "extra_asset": _asset_to_dict(info.extra_asset),
        "etag": info.etag,
    }


def _dict_to_release(data: dict) -> ReleaseInfo:
    return ReleaseInfo(
        key=str(data.get("key", "")),
        display_name=str(data.get("display_name", "")),
        repo=str(data.get("repo", "")),
        tag_name=str(data.get("tag_name", "unknown")),
        published_at=str(data.get("published_at", "")),
        html_url=str(data.get("html_url", "")),
        main_asset=_dict_to_asset(data.get("main_asset")),
        extra_asset=_dict_to_asset(data.get("extra_asset")),
        etag=str(data.get("etag", "")),
        from_cache=True,
    )


def load_releases_cache(cache_file: Path = RELEASES_CACHE_FILE) -> tuple[dict[str, ReleaseInfo], str]:
    """Load cached release metadata from runtime/cache/releases_cache.json."""
    if not cache_file.is_file():
        return {}, ""
    try:
        with cache_file.open("r", encoding="utf-8") as f:
            raw = json.load(f)
        updated_at = str(raw.get("updated_at", ""))
        items = raw.get("items", {})
        result: dict[str, ReleaseInfo] = {}
        if isinstance(items, dict):
            for key, entry in items.items():
                if isinstance(entry, dict):
                    result[key] = _dict_to_release(entry)
        return result, updated_at
    except Exception:
        return {}, ""


def save_releases_cache(
    releases: dict[str, ReleaseInfo],
    cache_file: Path = RELEASES_CACHE_FILE,
) -> str:
    """Persist release metadata and ETags to runtime/cache/releases_cache.json."""
    ensure_runtime_dirs()
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    payload = {
        "updated_at": updated_at,
        "items": {key: _release_to_dict(info) for key, info in releases.items()},
    }
    with cache_file.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    return updated_at


def _fetch_latest_release_web(
    key: str,
    repo: str,
    http_proxy: str = "",
    asset_pattern: str = "",
) -> ReleaseInfo:
    """Fallback scraper using github.com/releases/latest & expanded_assets (bypasses 60/hr API limit)."""
    meta = DEFAULT_REPOS[key]
    pattern_str = asset_pattern or meta["asset_pattern"]
    main_pattern = re.compile(pattern_str, re.IGNORECASE)
    sess = _get_session(http_proxy)

    r_latest = sess.get(f"https://github.com/{repo}/releases/latest", allow_redirects=True, timeout=REQUEST_TIMEOUT)
    r_latest.raise_for_status()
    tag_name = r_latest.url.rstrip("/").split("/")[-1]

    r_assets = sess.get(f"https://github.com/{repo}/releases/expanded_assets/{tag_name}", timeout=REQUEST_TIMEOUT)
    r_assets.raise_for_status()

    hrefs = re.findall(r'href=["\'](/[^"\']+/releases/download/[^"\']+)["\']', r_assets.text)
    assets: list[ReleaseAsset] = []
    seen_urls: set[str] = set()
    for rel_href in hrefs:
        full_url = f"https://github.com{rel_href}"
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)
        fname = urllib.parse.unquote(rel_href.split("/")[-1])
        assets.append(ReleaseAsset(name=fname, download_url=full_url, size=0))

    main_asset = next((a for a in assets if main_pattern.match(a.name)), None)
    extra_asset = None
    if "extra_asset_pattern" in meta:
        extra_pattern = re.compile(meta["extra_asset_pattern"], re.IGNORECASE)
        extra_asset = next((a for a in assets if extra_pattern.match(a.name)), None)

    return ReleaseInfo(
        key=key,
        display_name=meta["name"],
        repo=repo,
        tag_name=tag_name,
        published_at="",
        html_url=r_latest.url,
        main_asset=main_asset,
        extra_asset=extra_asset,
        raw_assets=assets,
        etag="",
        from_cache=False,
        via_web_fallback=True,
    )


def fetch_latest_release(
    key: str,
    repo: str,
    http_proxy: str = "",
    cached_info: Optional[ReleaseInfo] = None,
    asset_pattern: str = "",
    github_token: str = "",
) -> ReleaseInfo:
    """Fetch latest release metadata using pooled Session, optional token, ETag cache, and 403 web fallback."""
    meta = DEFAULT_REPOS[key]
    pattern_str = asset_pattern or meta["asset_pattern"]
    main_pattern = re.compile(pattern_str, re.IGNORECASE)

    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    headers = {"Accept": "application/vnd.github+json"}
    if github_token and github_token.strip():
        headers["Authorization"] = f"Bearer {github_token.strip()}"

    cache_matches_variant = (
        cached_info is not None
        and cached_info.repo == repo
        and cached_info.main_asset is not None
        and bool(main_pattern.match(cached_info.main_asset.name))
    )
    if cache_matches_variant and cached_info.etag:
        headers["If-None-Match"] = cached_info.etag

    sess = _get_session(http_proxy)
    resp = sess.get(api_url, headers=headers, timeout=REQUEST_TIMEOUT)
    if resp.status_code == 304 and cache_matches_variant:
        cached_info.from_cache = True
        cached_info.via_web_fallback = False
        return cached_info
    if resp.status_code in (403, 429):
        return _fetch_latest_release_web(key, repo, http_proxy=http_proxy, asset_pattern=pattern_str)
    resp.raise_for_status()

    new_etag = resp.headers.get("ETag", "") or ""
    data = resp.json()

    assets: list[ReleaseAsset] = [
        ReleaseAsset(
            name=item["name"],
            download_url=item["browser_download_url"],
            size=int(item.get("size", 0)),
        )
        for item in data.get("assets", [])
    ]

    main_asset = next((a for a in assets if main_pattern.match(a.name)), None)

    extra_asset = None
    if "extra_asset_pattern" in meta:
        extra_pattern = re.compile(meta["extra_asset_pattern"], re.IGNORECASE)
        extra_asset = next((a for a in assets if extra_pattern.match(a.name)), None)

    return ReleaseInfo(
        key=key,
        display_name=meta["name"],
        repo=repo,
        tag_name=data.get("tag_name", "unknown"),
        published_at=data.get("published_at", "")[:10],
        html_url=data.get("html_url", ""),
        main_asset=main_asset,
        extra_asset=extra_asset,
        notes=data.get("body", "") or "",
        raw_assets=assets,
        etag=new_etag,
        from_cache=False,
    )


def fetch_all_releases_concurrent(
    keys: list[str] | None = None,
    http_proxy: str = "",
    cached_releases: Optional[dict[str, ReleaseInfo]] = None,
    hekate_variant: str = "sc",
    github_token: str = "",
) -> dict[str, ReleaseInfo]:
    """Fetch latest releases for all specified components concurrently."""
    target_keys = keys or ["atmosphere", "hekate", "sys_patch"]
    cached_map = cached_releases or {}
    results: dict[str, ReleaseInfo] = {}
    hek_src = get_hekate_source(hekate_variant)

    def _repo_and_pat(k: str) -> tuple[str, str]:
        if k == "hekate":
            return hek_src["repo"], hek_src["asset_pattern"]
        return DEFAULT_REPOS[k]["repo"], DEFAULT_REPOS[k]["asset_pattern"]

    with ThreadPoolExecutor(max_workers=len(target_keys)) as pool:
        future_map = {}
        for key in target_keys:
            repo, pat = _repo_and_pat(key)
            fut = pool.submit(
                fetch_latest_release,
                key,
                repo,
                http_proxy,
                cached_map.get(key),
                pat,
                github_token,
            )
            future_map[fut] = key
        for fut in as_completed(future_map):
            key = future_map[fut]
            results[key] = fut.result()

    return {k: results[k] for k in target_keys}


def _probe_range_support(sess: requests.Session, url: str) -> tuple[str, int, bool]:
    """Follow redirects via HEAD to resolve final CDN URL, size, and Accept-Ranges support."""
    try:
        resp = sess.head(url, allow_redirects=True, timeout=REQUEST_TIMEOUT)
        if resp.status_code < 400:
            final_url = resp.url or url
            total = int(resp.headers.get("Content-Length") or 0)
            accepts_ranges = resp.headers.get("Accept-Ranges", "").lower() == "bytes"
            return final_url, total, accepts_ranges
    except Exception:
        pass
    return url, 0, False


def _download_single_stream(
    sess: requests.Session,
    url: str,
    tmp_path: Path,
    fallback_size: int,
    progress_cb: Optional[Callable[[int, int], None]],
    cancel_check: Optional[Callable[[], bool]],
) -> None:
    with sess.get(url, stream=True, timeout=DOWNLOAD_TIMEOUT) as resp:
        resp.raise_for_status()
        total = int(resp.headers.get("Content-Length") or fallback_size or 0)
        downloaded = 0
        with tmp_path.open("wb") as f:
            for chunk in resp.iter_content(chunk_size=CHUNK_SIZE):
                if cancel_check and cancel_check():
                    raise InterruptedError("下载已取消")
                if not chunk:
                    continue
                f.write(chunk)
                downloaded += len(chunk)
                if progress_cb:
                    progress_cb(downloaded, total)


def _download_range_parallel(
    sess: requests.Session,
    final_url: str,
    tmp_path: Path,
    total_size: int,
    workers: int,
    progress_cb: Optional[Callable[[int, int], None]],
    cancel_check: Optional[Callable[[], bool]],
) -> None:
    """Download a file in parallel byte ranges into a pre-allocated file."""
    with tmp_path.open("wb") as f:
        f.truncate(total_size)

    part_size = total_size // workers
    ranges: list[tuple[int, int]] = []
    for i in range(workers):
        start = i * part_size
        end = (total_size - 1) if i == workers - 1 else (start + part_size - 1)
        ranges.append((start, end))

    write_lock = threading.Lock()
    downloaded = 0

    def _fetch_chunk(start: int, end: int) -> None:
        nonlocal downloaded
        headers = {"Range": f"bytes={start}-{end}"}
        with sess.get(final_url, headers=headers, stream=True, timeout=DOWNLOAD_TIMEOUT) as resp:
            resp.raise_for_status()
            offset = start
            for chunk in resp.iter_content(chunk_size=CHUNK_SIZE):
                if cancel_check and cancel_check():
                    raise InterruptedError("下载已取消")
                if not chunk:
                    continue
                with write_lock:
                    with tmp_path.open("r+b") as fh:
                        fh.seek(offset)
                        fh.write(chunk)
                    offset += len(chunk)
                    downloaded += len(chunk)
                    if progress_cb:
                        progress_cb(downloaded, total_size)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_fetch_chunk, s, e) for s, e in ranges]
        for fut in as_completed(futures):
            fut.result()


def download_asset(
    asset: ReleaseAsset,
    dest_dir: Path | None = None,
    tag_name: str = "",
    http_proxy: str = "",
    progress_cb: Optional[Callable[[int, int], None]] = None,
    cancel_check: Optional[Callable[[], bool]] = None,
) -> Path:
    """Download a release asset into runtime/cache using pooled Keep-Alive & parallel Range chunks."""
    base_dir = dest_dir or RUNTIME_CACHE_DIR
    target_dir = base_dir / tag_name if tag_name else base_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    dest_path = target_dir / asset.name

    if dest_path.exists() and asset.size > 0 and dest_path.stat().st_size == asset.size:
        if progress_cb:
            progress_cb(asset.size, asset.size)
        return dest_path

    sess = _get_session(http_proxy)
    tmp_path = dest_path.with_suffix(dest_path.suffix + ".part")

    final_url, probed_size, accepts_ranges = _probe_range_support(sess, asset.download_url)
    total_size = probed_size or asset.size

    if accepts_ranges and total_size >= RANGE_THRESHOLD_BYTES:
        try:
            _download_range_parallel(
                sess=sess,
                final_url=final_url,
                tmp_path=tmp_path,
                total_size=total_size,
                workers=RANGE_WORKERS,
                progress_cb=progress_cb,
                cancel_check=cancel_check,
            )
            tmp_path.replace(dest_path)
            return dest_path
        except InterruptedError:
            raise
        except Exception:
            # Fall back cleanly to single-stream download if CDN rejects range
            pass

    _download_single_stream(
        sess=sess,
        url=final_url,
        tmp_path=tmp_path,
        fallback_size=asset.size,
        progress_cb=progress_cb,
        cancel_check=cancel_check,
    )
    tmp_path.replace(dest_path)
    return dest_path
