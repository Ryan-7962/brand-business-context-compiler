"""只读检查一组已校准的本地证据，Python 3.8+，无第三方依赖。"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys


def digest(name):
    path = Path(name)
    if path.anchor or ".." in path.parts or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError("仅接受工作目录内无跳转的相对路径")
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError("文件缺失、为空或不是常规文件")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return path.as_posix(), h.hexdigest()


def main():
    parser = argparse.ArgumentParser(
        description="从获准的项目根运行，按一份原件及其证据生成关联指纹。只读取明确指定的文件。",
        epilog="例：python3 check_binding.py batch1/N001 source/a.md notes/a.md 。首次核对内容后保存输出。"
               "复用时用同一命令追加 --expect 和上次指纹。退出 0 为生成或匹配，1 为变化，2 为输入异常。"
               "指纹只能比较文件绑定，不能证明初次配对正确、语义正确或已读完。")
    parser.add_argument("key", help="批次与来源号")
    parser.add_argument("original", help="原件相对路径")
    parser.add_argument("evidence", nargs="*", help="对应转写、截图等相对路径")
    parser.add_argument("--expect", help="上次已核实的 64 位十六进制指纹")
    args = parser.parse_args()
    if not args.key.strip() or (args.expect is not None and not re.fullmatch("[a-fA-F0-9]{64}", args.expect)):
        parser.error("需要有效来源键和指纹")
    try:
        original = digest(args.original)
        evidence = sorted(digest(p) for p in args.evidence)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    record = json.dumps([args.key, original, evidence], separators=(",", ":"))
    result = hashlib.sha256(record.encode("ascii")).hexdigest()
    if args.expect is not None and args.expect.lower() != result:
        print("来源、路径或文件内容已变，请先核对，勿沿用旧证据。", file=sys.stderr)
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
