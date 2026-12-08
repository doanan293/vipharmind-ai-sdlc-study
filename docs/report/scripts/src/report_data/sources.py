"""Đọc các file kết quả. Thiếu file nào thì khóa tương ứng là None."""

import tomllib
from pathlib import Path
from typing import Any

from report_data import b3

B3_DEFAULT = Path("/var/tmp/b3/main")


def load(root: Path, b3_root: Path = B3_DEFAULT, tasks_dir: Path | None = None) -> dict[str, Any]:
    """Dữ liệu B3 (`b3.load`) cộng mục `literature` từ docs/report/data/literature.toml."""
    root = Path(root)
    data = b3.load(Path(b3_root), Path(tasks_dir) if tasks_dir else root / "code" / "tasks-b3")
    lit = root / "docs" / "report" / "data" / "literature.toml"
    data["literature"] = tomllib.loads(lit.read_text(encoding="utf-8")) if lit.exists() else None
    return data
