"""项目配置。

所有敏感信息从环境变量读取，不写入代码或日志。
"""
from dataclasses import dataclass, field
from pathlib import Path
import os


@dataclass(frozen=True)
class Config:
    raw_data_dir: Path = Path("data/raw")
    processed_data_dir: Path = Path("data/processed")
    db_path: Path = Path("data/retail.duckdb")
    max_query_rows: int = 1000
    query_timeout_sec: int = 30

    # LLM 配置
    llm_mode: str = "fake"
    qwen_api_key: str = field(default="", repr=False)
    qwen_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    qwen_model: str = "qwen-plus"
    qwen_temperature: float = 0.0

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            raw_data_dir=Path(os.getenv("RAW_DATA_DIR", "data/raw")),
            processed_data_dir=Path(os.getenv("PROCESSED_DATA_DIR", "data/processed")),
            db_path=Path(os.getenv("DB_PATH", "data/retail.duckdb")),
            max_query_rows=int(os.getenv("MAX_QUERY_ROWS", "1000")),
            query_timeout_sec=int(os.getenv("QUERY_TIMEOUT_SEC", "30")),

            llm_mode=os.getenv("LLM_MODE", "fake").strip().lower(),
            qwen_api_key=(
                os.getenv("QWEN_API_KEY", "").strip()
                or os.getenv("DASHSCOPE_API_KEY", "").strip()
            ),
            qwen_base_url=os.getenv(
                "QWEN_BASE_URL",
                "https://dashscope.aliyuncs.com/compatible-mode/v1",
            ).strip(),
            qwen_model=os.getenv("QWEN_MODEL", "qwen-plus").strip(),
            qwen_temperature=float(os.getenv("QWEN_TEMPERATURE", "0.0")),
        )
