"""Claude Code 훅: studies/models.py가 바뀌면 docs/erd.md를 다시 만들어요.

Claude Code가 Edit/Write를 끝낸 뒤에 이 스크립트를 부르고,
어떤 파일을 고쳤는지는 표준입력(JSON)으로 알려 줘요.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "studies" / "models.py"


def main():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    except ValueError:
        return 0

    file_path = (data.get("tool_input") or {}).get("file_path")
    if not file_path or Path(file_path).resolve() != TARGET.resolve():
        return 0  # models.py가 아니면 아무것도 안 해요

    result = subprocess.run(
        [sys.executable, "manage.py", "make_erd"],
        cwd=ROOT,
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    output = result.stdout.decode("utf-8", "replace").strip()
    errors = result.stderr.decode("utf-8", "replace").strip()

    if result.returncode != 0:
        # 종료 코드 2: 오류 내용을 Claude에게 알려 줘요
        message = "make_erd 실행에 실패했어요. models.py에 오류가 없는지 확인해 주세요.\n" + errors
        sys.stderr.buffer.write(message.encode("utf-8"))
        return 2

    print(json.dumps({"systemMessage": output}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
