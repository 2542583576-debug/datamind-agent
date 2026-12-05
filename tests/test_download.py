"""下载脚本的单元测试：只测纯逻辑，不发网络请求。

重点验证 split_ranges 的正确性——分段如果切错了，
拼接出来的 zip 会损坏，而且很难定位问题。
"""

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.download_data import part_path, split_ranges  # noqa: E402


def test_split_ranges_covers_all_bytes():
    """所有分片拼起来必须恰好覆盖 [0, total-1]，不漏不重。"""
    total = 1000
    workers = 16
    ranges = split_ranges(total, workers)

    # 分片数量正确
    assert len(ranges) == workers

    # 第一片从 0 开始
    assert ranges[0][0] == 0

    # 最后一片吃到最后一个字节（这是最容易写错的地方）
    assert ranges[-1][1] == total - 1

    # 相邻分片首尾相接：前一片终点 + 1 == 后一片起点
    for i in range(len(ranges) - 1):
        assert ranges[i][1] + 1 == ranges[i + 1][0]

    # 总字节数守恒
    covered = sum(end - start + 1 for start, end in ranges)
    assert covered == total


def test_split_ranges_single_worker():
    """单线程时，一片覆盖整个文件。"""
    assert split_ranges(500, 1) == [(0, 499)]


def test_split_ranges_more_workers_than_bytes():
    """线程数超过字节数时，不能出现空分片或负数区间。

    整数除法 step = total // workers 会是 0，
    最后一吃到 total-1，前面的片是空区间 —— 这是要暴露的边界。
    """
    ranges = split_ranges(3, 10)
    # 每片至少 1 字节，且最后一片吃到末尾
    assert all(start <= end for start, end in ranges)
    assert ranges[-1][1] == 2


def test_split_ranges_rejects_invalid_input():
    """非法的 workers / total 必须报错，不能静默产出错误分片。"""
    with pytest.raises(ValueError):
        split_ranges(100, 0)
    with pytest.raises(ValueError):
        split_ranges(0, 4)


def test_part_path_is_stable():
    """分片路径必须稳定可预测——断点续传靠这个找到上次的文件。"""
    z = Path("data/raw/x.zip")
    assert part_path(z, 0) == Path("data/raw/x.zip.part0")
    assert part_path(z, 15) == Path("data/raw/x.zip.part15")
