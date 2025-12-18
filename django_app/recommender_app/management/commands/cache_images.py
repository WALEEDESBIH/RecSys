from __future__ import annotations

import hashlib
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
import requests
from django.conf import settings
from django.core.management.base import BaseCommand

from recommender_app.engine import DATA_PATH_CANDIDATES


def guess_ext(url: str, content_type: str | None) -> str:
    # من الرابط
    p = urlparse(url).path.lower()
    for ext in [".jpg", ".jpeg", ".png", ".webp", ".gif"]:
        if p.endswith(ext):
            return ".jpg" if ext == ".jpeg" else ext

    # من الـ Content-Type
    if content_type:
        ct = content_type.split(";")[0].strip().lower()
        return {
            "image/jpeg": ".jpg",
            "image/jpg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
            "image/gif": ".gif",
        }.get(ct, ".jpg")

    return ".jpg"


class Command(BaseCommand):
    help = "Download/cache remote phone images locally into static/img/phones to avoid hotlink/CORS issues."

    def add_arguments(self, parser):
        parser.add_argument("--csv", type=str, default="", help="Full path to CSV file (optional).")
        parser.add_argument("--limit", type=int, default=0, help="Optional max number of images to download (0 = all).")
        parser.add_argument("--timeout", type=int, default=20, help="HTTP timeout seconds.")
        parser.add_argument("--overwrite", action="store_true", help="Re-download even if file exists.")
        # اختياري: يكتب CSV جديد بعد ما يضيف عمود المسار المحلي
        parser.add_argument("--write-updated-csv", action="store_true", help="Save a new CSV with cached image paths.")
        parser.add_argument("--out-col", type=str, default="cachedImg", help="Column name for local cached image path.")

    def handle(self, *args, **opts):
        # 1) حدد مسار الداتا: يا من --csv يا من DATA_PATH_CANDIDATES
        path = None
        if opts["csv"]:
            path = Path(opts["csv"]).expanduser()
            if not path.exists():
                self.stderr.write(self.style.ERROR(f"CSV not found: {path}"))
                return
        else:
            for p in DATA_PATH_CANDIDATES:
                if p.exists():
                    path = p
                    break
            if path is None:
                self.stderr.write(self.style.ERROR("Dataset not found. Use --csv or put your CSV inside recommender_app/data/."))
                return

        df = pd.read_csv(path)

        if "imgURL" not in df.columns:
            self.stderr.write(self.style.ERROR("Dataset has no imgURL column. Nothing to cache."))
            return

        # 2) مجلد التخزين: project/static/img/phones
        base_static = Path(settings.BASE_DIR) / "static" / "img" / "phones"
        base_static.mkdir(parents=True, exist_ok=True)

        urls = [str(u).strip() for u in df["imgURL"].tolist() if str(u).strip()]
        if opts["limit"] and opts["limit"] > 0:
            urls = urls[: int(opts["limit"])]

        ok = 0
        skipped = 0
        failed = 0

        # اختياري: نخزن المسار المحلي لكل صف
        local_paths = []

        session = requests.Session()
        session.headers.update({"User-Agent": "Mozilla/5.0"})

        for idx, url in enumerate(urls, 1):
            try:
                # هاش للملف (اسم ثابت)
                file_hash = hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]

                # نجيب الصورة (stream + redirect)
                r = session.get(url, timeout=int(opts["timeout"]), allow_redirects=True, stream=True)
                r.raise_for_status()

                ext = guess_ext(url, r.headers.get("Content-Type"))
                filename = f"{file_hash}{ext}"
                out = base_static / filename

                # لو موجود وما بدك overwrite
                if out.exists() and not opts["overwrite"]:
                    skipped += 1
                else:
                    with open(out, "wb") as f:
                        for chunk in r.iter_content(chunk_size=1024 * 256):
                            if chunk:
                                f.write(chunk)
                    ok += 1

                # المسار اللي رح تستخدمه بالواجهة
                local_paths.append(f"/static/img/phones/{filename}")

            except Exception as e:
                failed += 1
                local_paths.append("")  # مكانه فاضي
                self.stderr.write(f"[{idx}/{len(urls)}] Failed: {url} -> {e}")

        # 3) لو بدك تكتب CSV جديد فيه عمود cachedImg
        if opts["write_updated_csv"]:
            out_col = opts["out_col"]
            # نضمن نفس طول df (لو كان df أطول من urls بسبب قيم فاضية)
            # أسهل حل: ننشئ عمود فاضي وبعدين نعبّي حسب الصفوف اللي فيها imgURL
            df[out_col] = ""
            mask = df["imgURL"].astype(str).str.strip().ne("")
            df.loc[mask, out_col] = local_paths

            new_path = path.with_name(path.stem + "_with_cached_images.csv")
            df.to_csv(new_path, index=False, encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Updated CSV saved: {new_path}"))

        self.stdout.write(self.style.SUCCESS(f"Done. downloaded={ok} skipped={skipped} failed={failed}"))
        self.stdout.write(self.style.SUCCESS(f"Cached images folder: {base_static}"))
