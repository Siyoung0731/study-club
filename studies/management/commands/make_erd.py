"""studies 앱의 모델을 읽어서 docs/erd.md의 자동 구간을 다시 만드는 명령.

사용법: uv run python manage.py make_erd

docs/erd.md 안의 "ERD:START" ~ "ERD:END" 표시 사이만 바꾸고,
그 바깥(손으로 쓴 설명)은 건드리지 않아요.
"""

import re
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, models

APP_LABEL = "studies"

START = (
    "<!-- ERD:START 여기부터 ERD:END 까지는 "
    "`uv run python manage.py make_erd`가 자동으로 만들어요. 직접 고치지 마세요. -->"
)
END = "<!-- ERD:END -->"
AUTO_BLOCK = re.compile(r"<!-- ERD:START.*?<!-- ERD:END -->", re.DOTALL)

FENCE = "```"

# on_delete 종류별 설명 (부모를 지웠을 때 자식이 어떻게 되는지)
ON_DELETE_TEXT = {
    "CASCADE": "자식도 같이 삭제돼요",
    "PROTECT": "자식이 있으면 삭제가 막혀요 (오류)",
    "RESTRICT": "자식이 있으면 삭제가 막혀요 (오류)",
    "SET_NULL": "자식의 연결 열이 비워져요 (NULL)",
    "SET_DEFAULT": "자식의 연결 열이 기본값으로 바뀌어요",
    "DO_NOTHING": "아무것도 안 해요 (DB 오류가 날 수 있어요)",
}

TEMPLATE = """# 데이터 구조 (ERD)

`{app}` 앱의 모델이 DB에서 어떤 테이블이 되고, 서로 어떻게 연결되는지 정리한 문서예요.

{block}

## 직접 쓰는 설명

이 아래는 손으로 쓰는 구간이라 자동으로 바뀌지 않아요.
"""


def clean(text):
    """mermaid 따옴표 안에 넣어도 깨지지 않게 다듬어요."""
    return str(text).replace('"', "'").replace("\n", " ")


def mermaid_type(field):
    """DB 타입 이름을 mermaid가 받는 글자로 바꿔요. 예: varchar(100) -> varchar_100"""
    db_type = field.db_type(connection) or field.get_internal_type()
    return re.sub(r"\W+", "_", db_type).strip("_")


def field_note(field):
    """열 옆에 붙일 짧은 설명을 만들어요."""
    if isinstance(field, models.AutoField):
        return "자동 생성"
    parts = [str(field.verbose_name)]
    if field.many_to_one:
        target = f"{field.related_model._meta.db_table}.{field.target_field.column}"
        parts.append(f"{target} 참조")
    if field.choices:
        parts.append("선택지 " + " / ".join(str(value) for value, _ in field.flatchoices))
    if getattr(field, "auto_now_add", False):
        parts.append("처음 저장할 때 자동")
    elif getattr(field, "auto_now", False):
        parts.append("저장할 때마다 자동")
    elif field.blank:
        parts.append("비어 있어도 됨")
    if field.has_default() and not callable(field.default):
        default = field.get_default()
        parts.append(f"기본값 {getattr(default, 'value', default)}")
    return ", ".join(parts)


def foreign_keys(app_models):
    """앱 안의 모든 외래키(다른 모델을 가리키는 열)를 차례로 내보내요."""
    for model in app_models:
        for field in model._meta.concrete_fields:
            if field.many_to_one:
                yield field


def on_delete_name(field):
    return field.remote_field.on_delete.__name__


def cascade_descendants(model):
    """model을 지울 때 CASCADE로 줄줄이 같이 지워지는 모델들을 찾아요."""
    found = []
    queue = [model]
    while queue:
        current = queue.pop(0)
        for rel in current._meta.related_objects:
            child = rel.related_model
            if getattr(rel, "on_delete", None) is models.CASCADE and child not in found and child is not model:
                found.append(child)
                queue.append(child)
    return found


def build_block(app_models):
    lines = [START, "", "## ER 다이어그램", "", f"{FENCE}mermaid", "erDiagram"]

    for field in foreign_keys(app_models):
        parent = field.related_model._meta.db_table
        child = field.model._meta.db_table
        left = "|o" if field.null else "||"  # 연결이 필수가 아니면 |o
        accessor = field.remote_field.get_accessor_name()
        lines.append(f'    {parent} {left}--o{{ {child} : "{accessor} ({on_delete_name(field)})"')

    for model in app_models:
        lines += ["", f"    {model._meta.db_table} {{"]
        for field in model._meta.concrete_fields:
            key = " PK" if field.primary_key else (" FK" if field.many_to_one else "")
            lines.append(f'        {mermaid_type(field)} {field.column}{key} "{clean(field_note(field))}"')
        lines.append("    }")
    lines += [FENCE, ""]

    lines += [
        "## 테이블과 모델 이름",
        "",
        "| 모델 | 실제 테이블 이름 | 화면에 보이는 이름 | 기본 정렬 |",
        "|---|---|---|---|",
    ]
    for model in app_models:
        ordering = ", ".join(model._meta.ordering) or "없음"
        lines.append(
            f"| `{model.__name__}` | `{model._meta.db_table}` | {model._meta.verbose_name} | {ordering} |"
        )
    lines += ["", "기본 정렬에서 `-`가 앞에 붙으면 큰 값부터(최신순)라는 뜻이에요.", ""]

    lines += [
        "## 관계와 on_delete",
        "",
        "| 부모 | 자식 | 연결 열 | 종류 | on_delete | 부모를 지우면 |",
        "|---|---|---|---|---|---|",
    ]
    for field in foreign_keys(app_models):
        name = on_delete_name(field)
        kind = "1 : N (연결 없이도 가능)" if field.null else "1 : N (연결 필수)"
        lines.append(
            f"| `{field.related_model._meta.db_table}` | `{field.model._meta.db_table}` "
            f"| `{field.column}` | {kind} | `{name}` | {ON_DELETE_TEXT.get(name, '직접 확인이 필요해요')} |"
        )
    lines.append("")

    lines += ["## 지우면 같이 지워지는 것 (CASCADE 기준)", "", "| 지우는 것 | 같이 지워지는 것 |", "|---|---|"]
    for model in app_models:
        names = [f"{m._meta.verbose_name}(`{m._meta.db_table}`)" for m in cascade_descendants(model)]
        lines.append(f"| {model._meta.verbose_name}(`{model._meta.db_table}`) | {', '.join(names) or '없음'} |")
    lines.append("")

    lines += ["## 코드에서 부르는 이름", "", "| 하는 일 | 코드 |", "|---|---|"]
    for field in foreign_keys(app_models):
        parent = field.related_model
        child = field.model
        accessor = field.remote_field.get_accessor_name()
        lines.append(
            f"| {parent._meta.verbose_name}에서 {child._meta.verbose_name} 목록 "
            f"| `{parent._meta.model_name}.{accessor}.all()` |"
        )
        lines.append(
            f"| {child._meta.verbose_name}에서 {parent._meta.verbose_name} 찾기 "
            f"| `{child._meta.model_name}.{field.name}` |"
        )

    lines += ["", END]
    return "\n".join(lines)


class Command(BaseCommand):
    help = "studies 모델을 읽어서 docs/erd.md의 자동 구간(ERD 그림과 표)을 다시 만들어요."

    def handle(self, *args, **options):
        try:
            app_models = list(apps.get_app_config(APP_LABEL).get_models())
        except LookupError:
            raise CommandError(f"'{APP_LABEL}' 앱을 찾을 수 없어요.")

        block = build_block(app_models)
        doc_path = Path(settings.BASE_DIR) / "docs" / "erd.md"

        if doc_path.exists():
            old = doc_path.read_text(encoding="utf-8")
            if not AUTO_BLOCK.search(old):
                raise CommandError(
                    "docs/erd.md에서 ERD:START ~ ERD:END 표시를 찾지 못했어요. "
                    "자동 구간을 어디에 넣을지 몰라서 아무것도 바꾸지 않았어요."
                )
            new = AUTO_BLOCK.sub(lambda match: block, old, count=1)
        else:
            old = None
            doc_path.parent.mkdir(parents=True, exist_ok=True)
            new = TEMPLATE.format(app=APP_LABEL, block=block)

        if new == old:
            self.stdout.write("docs/erd.md: 바뀐 내용이 없어요.")
            return

        doc_path.write_text(new, encoding="utf-8", newline="\n")
        self.stdout.write("docs/erd.md: 모델에 맞게 다시 만들었어요.")
