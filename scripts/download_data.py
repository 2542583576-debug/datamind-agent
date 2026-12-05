"""多线程分段下载 UCI Online Retail II 数据集。

为什么需要它：
    UCI 服务器在美国加州，国内单连接下载经常只有几十 KB/s。
    这个脚本把文件切成 N 段并行下载，再把分片拼接成完整文件。
    同时支持断点续传——中断后重跑同一条命令，已下载的分片不会重下。

用法：
    python scripts/download_data.py                  # 默认 16 线程
    python scripts/download_data.py --workers 8      # 8 线程
    python scripts/download_data.py --verify-only    # 已下载完成，只做核验和解压

说明：
    只依赖 Python 标准库（urllib / concurrent.futures / zipfile），
    因为本机安全策略拦截了带原生扩展的第三方库。
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

# 让脚本能 import src 下的模块（脚本在 scripts/，项目根在上一级）
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.schema import SOURCE_INFO  # noqa: E402

# UCI 官方直链（static/public/数据集ID/文件名）
DOWNLOAD_URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
DEFAULT_ZIP = PROJECT_ROOT / "data" / "raw" / "online_retail_II.zip"

# 请求头伪装成浏览器。部分服务器会拒绝无 User-Agent 的请求。
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; DataMindDownloader/1.0)"}


def probe(url: str, timeout: int = 30) -> tuple[int, bool]:
    """探测文件总大小，并判断服务器是否支持 Range 分段。

    返回一个元组 (总字节数, 是否支持 Range)。
    原理：发一个只取第 1 个字节的请求（Range: bytes=0-0）。
      - 服务器返回 206 + Content-Range: bytes 0-0/总数  → 支持分段
      - 服务器返回 200（忽略 Range）                    → 只能整文件下载
    """
    req = urllib.request.Request(url, headers={**HEADERS, "Range": "bytes=0-0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        content_range = resp.headers.get("Content-Range")
        status = resp.status
        content_length = resp.headers.get("Content-Length")

    # 206 Partial Content + Content-Range 是支持分段的铁证
    if status == 206 and content_range:
        total = int(content_range.rsplit("/", 1)[-1])
        return total, True

    # 不支持分段时，退而求其次从 Content-Length 拿总大小
    if content_length:
        return int(content_length), False

    raise RuntimeError("服务器未返回文件大小，无法下载。请检查 URL 或网络。")


def split_ranges(total: int, workers: int) -> list[tuple[int, int]]:
    """把 [0, total-1] 切成 workers 段，每段是一个 (起点, 终点) 闭区间。

    例：total=10, workers=3 → [(0,2), (3,5), (6,9)]
    注意最后一段要吃到 total-1，否则会漏掉末尾字节。
    """
    if workers < 1:
        raise ValueError("workers 必须 >= 1")
    if total < 1:
        raise ValueError("total 必须 >= 1")

    # 线程数不能超过字节数。否则 step = total // workers 会变成 0，
    # 前面若干片会算出 (start, start-1) 这种空区间，拼接时出错。
    workers = min(workers, total)

    step = total // workers
    ranges = []
    for i in range(workers):
        start = i * step
        end = total - 1 if i == workers - 1 else (i + 1) * step - 1
        ranges.append((start, end))
    return ranges


def part_path(zip_path: Path, index: int) -> Path:
    """第 index 个分片的临时文件名。固定命名是断点续传的基础。"""
    return Path(f"{zip_path}.part{index}")


def download_range(url: str, start: int, end: int, dest: Path, timeout: int = 120) -> str:
    """下载一个字节范围到独立分片文件，返回 'cached' 或 'downloaded'。

    先检查分片是否已存在且长度正确——这就是断点续传：
    上一次跑到这里中断了，这次直接跳过，不重复下。
    """
    expected = end - start + 1
    if dest.exists() and dest.stat().st_size == expected:
        return "cached"

    req = urllib.request.Request(
        url, headers={**HEADERS, "Range": f"bytes={start}-{end}"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()

    # 服务器可能不理 Range 直接返回整文件，这里必须校验长度，防止拼接出错
    if len(data) != expected:
        raise RuntimeError(f"分片长度不符：期望 {expected} 字节，实得 {len(data)} 字节")

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return "downloaded"


def merge_parts(zip_path: Path, ranges: list[tuple[int, int]]) -> None:
    """按分片编号顺序拼接成完整文件。"""
    with zip_path.open("wb") as out:
        for i in range(len(ranges)):
            out.write(part_path(zip_path, i).read_bytes())


def sha256_of(path: Path) -> str:
    """计算文件 SHA256，用于核验下载完整性。分块读，避免一次性载入内存。"""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_and_extract(zip_path: Path) -> None:
    """核验 zip 完整性，打印 SHA256，并解压到 raw 目录。"""
    print(f"  SHA256: {sha256_of(zip_path)}")
    print(f"  文件大小: {zip_path.stat().st_size:,} 字节")

    # zipfile 会在读取时校验 CRC，坏文件会在这里抛异常
    with zipfile.ZipFile(zip_path) as zf:
        bad = zf.testzip()
        if bad:
            raise RuntimeError(f"zip 内文件损坏：{bad}")
        names = zf.namelist()
        zf.extractall(zip_path.parent)

    print("  解压完成，文件列表：")
    for name in names:
        print(f"    - {name}")
    print("  下一步用 audit_data.py 核验行数、字段、时间范围。")


def download(url: str, dest: Path, workers: int) -> None:
    """主流程：探测 → 分段并行下载 → 拼接 → 核验解压。"""
    print(f"探测文件大小与分段支持：{url}")
    total, supports_range = probe(url)
    print(f"  总大小: {total:,} 字节（{total / 1024 / 1024:.1f} MB）")
    print(f"  支持分段: {'是' if supports_range else '否'}")

    if not supports_range:
        # 服务器不支持 Range 时， workers 强制降为 1，避免重复下载整文件
        print("  警告：服务器不支持分段，退化为单线程下载。")
        workers = 1

    ranges = split_ranges(total, workers)
    print(f"开始下载：{workers} 个线程，每个分片约 {ranges[0][1] - ranges[0][0] + 1:,} 字节")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(download_range, url, s, e, part_path(dest, i)): i
            for i, (s, e) in enumerate(ranges)
        }
        done = 0
        for future in as_completed(futures):
            i = futures[future]
            result = future.result()  # 分片失败会在这里抛异常，不会静默拼接
            done += 1
            mark = "已存在" if result == "cached" else "完成"
            print(f"  分片 {i + 1}/{workers} {mark}（{done}/{workers}）")

    print("拼接分片...")
    merge_parts(dest, ranges)

    # 分片都拼完了，临时文件就没用了
    for i in range(len(ranges)):
        part_path(dest, i).unlink(missing_ok=True)

    print("核验并解压...")
    verify_and_extract(dest)
    print(f"完成：{dest}")


def main() -> None:
    parser = argparse.ArgumentParser(description="多线程下载 UCI Online Retail II")
    parser.add_argument("--url", default=DOWNLOAD_URL, help="下载链接")
    parser.add_argument("--output", type=Path, default=DEFAULT_ZIP, help="zip 保存路径")
    parser.add_argument("--workers", type=int, default=16, help="并行线程数，默认 16")
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="跳过下载，只核验并解压已有的 zip",
    )
    args = parser.parse_args()

    print(f"数据集：{SOURCE_INFO['name']}（{SOURCE_INFO['doi']}）")
    if args.verify_only:
        if not args.output.exists():
            parser.error(f"文件不存在：{args.output}")
        verify_and_extract(args.output)
    else:
        download(args.url, args.output, args.workers)


if __name__ == "__main__":
    main()
