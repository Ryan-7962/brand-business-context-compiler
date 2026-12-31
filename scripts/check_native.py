"""Read-only check of the native seven-column index and its local destinations."""
import argparse
from pathlib import Path
import re
import sys
from urllib.parse import unquote


def local_file(root, cell):
    link = re.fullmatch(r"\[[^\]]+\]\((.+)\)", cell)
    raw = unquote(link[1] if link else cell).strip("<>")
    if not raw or raw.startswith(("/", "\\")) or any(c in raw for c in (":", "\\", "?", "#", "\0")):
        raise ValueError("需要项目内的相对文件路径")
    path = root
    for piece in Path(raw).parts:
        path = path.parent if piece == ".." else path / piece
        if path != root.parent and root.parent not in path.parents:
            raise ValueError("路径越出项目")
        if path.is_symlink():
            raise ValueError("链接跳转需另核")
        if not path.exists():
            raise ValueError("路径不存在，请核文件名和扩展名")
    if not path.is_file() or not path.stat().st_size:
        raise ValueError("目标不是有效的非空文件")
    return path


def check(root):
    index = root / "00_index.md"
    docs = root / "documents"
    if root.is_symlink() or index.is_symlink() or docs.is_symlink() or not index.is_file():
        raise ValueError("需要真实的原生 Wiki 目录与索引")
    seen = set()
    records = index.read_text(encoding="utf-8-sig").splitlines()
    rows = []
    for i, line in enumerate(records, 1):
        line = line.strip()
        if not line.startswith("|"):
            if rows:
                break
            continue
        row = [c.strip() for c in re.split(r"(?<!\\)\|", line[1:-1])]
        if not line.endswith("|") or len(row) != 7 or not all(row):
            raise ValueError(f"第 {i} 行需要七个非空列")
        rows.append((i, row))
    if len(rows) < 3 or rows[0][1][0] != "本地号" or not all(re.fullmatch(":?-{3,}:?", c) for c in rows[1][1]):
        raise ValueError("首表应为原生 Wiki 索引，含本地号、分隔行及来源行")
    for i, row in rows[2:]:
        try:
            doc = local_file(root, row[3])
            if doc.parent != docs or doc.name != row[0] + ".md" or doc in seen:
                raise ValueError("知识页编号、路径或唯一性不符")
            seen.add(doc)
            local_file(root, row[4])
        except ValueError as error:
            raise ValueError(f"第 {i} 行 {row[0]}，{error}") from error
    if seen != set(docs.glob("*.md")):
        raise ValueError("索引未覆盖全部知识页")
    return len(seen)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="只读检查原生 Wiki 索引首表的知识页与原件链接，不验证内容。")
    parser.add_argument("root", type=Path, help="原生 Wiki 目录，项目根为其上一级")
    try:
        total = check(parser.parse_args().root.absolute())
    except (OSError, ValueError) as error:
        sys.exit(str(error))
    print(f"已核对 {total} 行索引的本地路径和知识页映射。未验证文件内容或原件清单。")
