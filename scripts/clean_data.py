"""T1.2：把原始 xlsx 清洗进 DuckDB，并产出清洗报告。"""
import argparse
import hashlib
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import duckdb
import pandas as pd
from openpyxl import load_workbook  # 测试夹具仍用它造合成数据

from src.config import Config
from src.schema import RAW_COLUMNS, RAW_HEADER, SOURCE_INFO, DERIVED_COLUMNS, QUERY_TABLE

CANONICAL = tuple(s.name for s in RAW_COLUMNS)
TYPE_MAP = {"str": "VARCHAR", "int": "INTEGER", "datetime": "TIMESTAMP", "float": "DOUBLE"}
INTERNAL_TABLE = "transactions_internal"

def sha256_of(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_missing(v):
    """统一判断缺失值：None / pandas.NA / NaN 都算缺失。"""
    if v is None:
        return True
    try:
        return bool(pd.isna(v))
    except (TypeError, ValueError):
        return False


def iter_frames(path):
    """用 calamine 引擎读 xlsx（Rust 实现，比 openpyxl 快一个数量级）。

    每个 sheet 读成一个 DataFrame，规范列名后 yield。
    不做逐行 Python 循环——DuckDB 能直接消费整个 DataFrame。
    """
    xls = pd.ExcelFile(path, engine="calamine")
    rename = {s.raw_name: s.name for s in RAW_COLUMNS}
    for sheet in xls.sheet_names:
        df = pd.read_excel(xls, sheet_name=sheet, engine="calamine")
        header = tuple(df.columns)
        if header != RAW_HEADER:
            raise ValueError(f"字段顺序与预期不符：{header} != {RAW_HEADER}")
        df = df[list(RAW_HEADER)].rename(columns=rename)[list(CANONICAL)]
        # CustomerID 在源数据是 float（如 13085.0），规范成整数字符串
        cid = df["CustomerID"]
        df["CustomerID"] = cid.map(
            lambda v: None if _is_missing(v)
            else (str(int(v)) if isinstance(v, float) and v.is_integer() else str(v).strip())
        )
        yield df

def _relation_type(conn, name: str) -> str | None:
    """查询 DuckDB 中某个对象是 TABLE 还是 VIEW。"""
    row = conn.execute(
        "SELECT table_type FROM information_schema.tables "
        "WHERE lower(table_name) = lower(?)",
        [name],
    ).fetchone()
    return row[0].upper() if row else None

def _ddl(with_flags):
    parts = [f'"{s.name}" {TYPE_MAP[s.dtype]}' for s in RAW_COLUMNS]
    if with_flags:
        parts += ["is_cancelled BOOLEAN", "is_return BOOLEAN",
                  "is_invalid_price BOOLEAN", "has_customer BOOLEAN", "Revenue DOUBLE"]
    return ", ".join(parts)


def create_schema(conn):
    conn.execute(f"CREATE OR REPLACE TABLE raw_transactions ({_ddl(False)})")

    # 兼容旧库：旧版本里 transactions 是真表，新版要改成视图。
    query_type = _relation_type(conn, QUERY_TABLE)
    if query_type is not None and "VIEW" not in query_type:
        # 旧库中的 transactions 是 TABLE，不能直接 CREATE OR REPLACE VIEW。
        # 这里先删掉旧表，后面会从 xlsx 重新导入并重建数据。
        conn.execute(f"DROP TABLE IF EXISTS {QUERY_TABLE}")

    conn.execute(f"CREATE OR REPLACE TABLE {INTERNAL_TABLE} ({_ddl(True)})")
    cols = ", ".join(f'"{s.name}"' for s in RAW_COLUMNS) + ", " + ", ".join(DERIVED_COLUMNS)
    conn.execute(
        f"CREATE OR REPLACE VIEW {QUERY_TABLE} AS "
        f"SELECT {cols} FROM {INTERNAL_TABLE}"
    )


def load_raw(conn, path):
    """整表批量导入：把 DataFrame 注册成 DuckDB 视图，一条 SQL 落库。

    比 executemany 逐行插入快几个数量级——这是 DuckDB 的正确用法。
    """
    written = 0
    for i, df in enumerate(iter_frames(path)):
        view = f"_sheet_{i}"
        conn.register(view, df)
        conn.execute(f"INSERT INTO raw_transactions SELECT * FROM {view}")
        conn.unregister(view)
        written += len(df)
        print(f"  已写入 sheet {i + 1}：{len(df):,} 行（累计 {written:,}）", flush=True)
    return conn.execute("SELECT count(*) FROM raw_transactions").fetchone()[0]


def build_clean(conn):
    conn.execute(f"""
    INSERT INTO {INTERNAL_TABLE}
    SELECT
      InvoiceNo, StockCode,
      COALESCE(NULLIF(trim(Description), ''), 'UNKNOWN') AS Description,
      Quantity, InvoiceDate, UnitPrice, CustomerID, Country,
      CASE WHEN InvoiceNo LIKE 'C%' THEN TRUE ELSE FALSE END AS is_cancelled,
      CASE WHEN Quantity < 0 THEN TRUE ELSE FALSE END AS is_return,
      CASE WHEN UnitPrice <= 0 THEN TRUE ELSE FALSE END AS is_invalid_price,
      CASE WHEN CustomerID IS NOT NULL AND trim(CustomerID) <> '' THEN TRUE ELSE FALSE END AS has_customer,
      CASE WHEN UnitPrice > 0 THEN Quantity * UnitPrice ELSE NULL END AS Revenue
    FROM raw_transactions
    """)
    return conn.execute(f"SELECT count(*) FROM {INTERNAL_TABLE}").fetchone()[0]



def rule_counts(conn):
    return conn.execute("""
    SELECT
      sum(CASE WHEN is_cancelled THEN 1 ELSE 0 END),
      sum(CASE WHEN is_return THEN 1 ELSE 0 END),
      sum(CASE WHEN is_invalid_price THEN 1 ELSE 0 END),
      sum(CASE WHEN NOT has_customer THEN 1 ELSE 0 END)
    FROM transactions
    """).fetchone()


def cross_tab(conn):
    return conn.execute("""
    SELECT is_cancelled, is_return, is_invalid_price, has_customer, count(*) AS n
    FROM transactions GROUP BY ALL ORDER BY n DESC
    """).fetchall()


def write_report(conn, path, src, db_path):
    n_raw, n_clean = [
        conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        for t in ("raw_transactions", "transactions")
    ]
    cancelled, returns, invalid, no_customer = rule_counts(conn)
    lines = [
        "# DataMind 清洗报告", "",
        "> 由 scripts/clean_data.py 自动生成；数字全部来自 DuckDB 查询，禁止手改。", "",
        "## 1. 数据来源", "",
        f"- 数据集：{SOURCE_INFO['name']}（{SOURCE_INFO['provider']}，id={SOURCE_INFO['dataset_id']}）",
        f"- DOI：{SOURCE_INFO['doi']}；许可：{SOURCE_INFO['license']}",
        f"- 原始文件：{src}", f"- SHA256：{sha256_of(src)}", "",
        "## 2. 行数", "",
        f"- 清洗前 raw_transactions：**{n_raw:,}**",
        f"- 清洗后 transactions：**{n_clean:,}**（只加列，不删行）", "",
        "## 3. 规则命中", "",
        f"- 取消单（InvoiceNo 以 C 开头）：**{cancelled:,}**",
        f"- 负数 Quantity：**{returns:,}**",
        f"- 单价 ≤ 0：**{invalid:,}**",
        f"- CustomerID 缺失：**{no_customer:,}**", "",
        "## 4. 交叉表", "",
        "| is_cancelled | is_return | is_invalid_price | has_customer | 行数 |",
        "| --- | --- | --- | --- | ---: |",
    ]
    for r in cross_tab(conn):
        lines.append("| " + " | ".join(str(x) for x in r) + " |")
    lines += ["", f"- 数据库：{db_path}", ""]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def main():
    cfg = Config.from_env()
    p = argparse.ArgumentParser(description="清洗 Online Retail II 到 DuckDB")
    p.add_argument("--input", type=Path, default=Path("data/raw/online_retail_II.xlsx"))
    p.add_argument("--db", type=Path, default=cfg.db_path)
    p.add_argument("--output", type=Path, default=Path("docs/data_cleaning.md"))
    a = p.parse_args()
    conn = duckdb.connect(str(a.db))
    try:
        create_schema(conn)
        n = load_raw(conn, a.input)
        m = build_clean(conn)
        write_report(conn, a.output, a.input, a.db)
        print(f"完成：raw={n:,} clean={m:,} 报告={a.output}")
    finally:
        conn.close()

# 下面两行手打，别复制（防零宽空格）
if __name__ == "__main__":
    main()
