import json
import re
import time
import hashlib
import random
from pathlib import Path

import requests
from ddgs import DDGS


def _safe_filename(s: str, max_len: int = 80) -> str:
    s = re.sub(r"[\\/:*?\"<>|]+", "_", s)
    s = s.strip().replace(" ", "_")
    s = s.replace(" ", "_")
    return s[:max_len] if len(s) > max_len else s


def ddg_image_urls(query: str, max_results: int = 200, max_retries: int = 6) -> list[str]:
    """
    ddgsを使って画像URLを取得。
    403/RateLimit系が出たら指数バックオフで待って再試行。
    """
    wait = 2.0
    for attempt in range(max_retries):
        try:
            urls: list[str] = []
            with DDGS() as ddgs:
                for r in ddgs.images(query, max_results=max_results):
                    u = r.get("image")
                    if u:
                        urls.append(u)

            # 重複除去（順序維持）
            return list(dict.fromkeys(urls))

        except Exception as e:
            msg = str(e)
            if "Ratelimit" in msg or "403" in msg:
                sleep_s = wait + random.random()
                print(f"[ddgs] rate limited. sleep {sleep_s:.1f}s (attempt {attempt+1}/{max_retries})")
                time.sleep(sleep_s)
                wait = min(wait * 2, 60.0)
                continue
            raise  # それ以外は想定外なので落としてOK

    print("[ddgs] rate limit persists. returning empty list.")
    return []


def download_one(session: requests.Session, url: str, save_path: Path, timeout: int = 25) -> bool:
    """
    画像を1枚DL。失敗理由が分かるように最低限ログを出す。
    """
    try:
        headers = {
            "User-Agent": session.headers.get("User-Agent", ""),
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        }
        resp = session.get(url, timeout=timeout, stream=True, headers=headers)
        if resp.status_code != 200:
            # 403/404多いので、最初の数回だけ見えるように短くログ
            print(f"[dl] status={resp.status_code} url={url[:80]}")
            return False

        ctype = resp.headers.get("Content-Type", "").lower()
        if not ctype.startswith("image/"):
            print(f"[dl] not-image ctype={ctype} url={url[:80]}")
            return False

        tmp_path = save_path.with_suffix(save_path.suffix + ".part")
        with open(tmp_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=1024 * 64):
                if chunk:
                    f.write(chunk)

        tmp_path.replace(save_path)
        return True

    except requests.RequestException as e:
        print(f"[dl] exc={type(e).__name__} url={url[:80]}")
        return False

    finally:
        part = save_path.with_suffix(save_path.suffix + ".part")
        if part.exists():
            try:
                part.unlink()
            except Exception:
                pass


def run_from_config(config_path: str):
    cfg = json.loads(Path(config_path).read_text(encoding="utf-8"))

    out_root = Path(cfg["output_dir"])
    safesearch = cfg.get("safesearch", "moderate")  # 互換用（ddgsでは直接使わない）
    _ = safesearch

    base_object = cfg["base_object"]

    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/120.0 Safari/537.36"
    })

    total_saved = 0

    for cat in cfg["categories"]:
        name = cat["name"]
        query = cat["template"].format(obj=base_object)
        target = int(cat["target"])

        cat_dir = out_root / name / "images"
        cat_dir.mkdir(parents=True, exist_ok=True)

        saved = len(list(cat_dir.glob("*.*")))
        need = max(0, target - saved)
        if need == 0:
            print(f"[{name}] already has {saved}/{target}")
            continue

        # 失敗を見越して候補URLは多めに（needが大きいときは更に多め）
        url_pool_size = max(need * 6, 120)

        urls = ddg_image_urls(query=query, max_results=url_pool_size)
        print(f"[{name}] query='{query}' need={need} url_candidates={len(urls)}")

        if len(urls) == 0:
            print(f"[{name}] no urls (likely rate limit). try later or reduce frequency.")
            continue

        for url in urls:
            if saved >= target:
                break

            h = hashlib.sha1(url.encode("utf-8")).hexdigest()[:10]
            fname = f"{_safe_filename(name)}_{saved+1:04d}_{h}.jpg"
            save_path = cat_dir / fname

            if save_path.exists():
                continue

            ok = download_one(session, url, save_path)
            if ok:
                saved += 1
                total_saved += 1
                time.sleep(0.25)  # 少しゆっくり（弾かれにくくする）
            else:
                time.sleep(0.10)

        print(f"[{name}] saved={saved}/{target} -> {cat_dir}")
        time.sleep(2.0)  # カテゴリ間で待機（レート制限回避）

    print(f"done. total_saved_added={total_saved}")


if __name__ == "__main__":
    run_from_config("config.json")
