"""스크린샷 이미지를 Claude에게 보여 주고, 관리자 입력칸에 넣을 값을 뽑아 낸다.

사용 순서
1. extract_from_screenshot()이 이미지를 Claude API로 보내 값을 JSON으로 받는다.
2. 받은 값을 관리자 "추가" 화면 주소(?title=...&category=...)에 실어 보낸다.
3. 사람이 화면에서 값을 확인하고 저장 버튼을 누른다. (읽기 실수를 걸러 내기 위해서)

API 키는 환경 변수 ANTHROPIC_API_KEY에서 읽는다. 코드에 직접 적지 않는다.
"""

import base64
import json

import anthropic

from .models import Post, Study

# 사용할 Claude 모델. 비용을 줄이고 싶으면 "claude-sonnet-5-5"로 바꿔도 된다.
MODEL = "claude-opus-5-5"

# 한 번에 읽을 수 있는 이미지 크기 한도 (Claude API 한도는 5MB)
MAX_IMAGE_BYTES = 5 * 1024 * 1024

ALLOWED_MEDIA_TYPES = {"image/png", "image/jpeg", "image/gif", "image/webp"}


class ScreenshotError(Exception):
    """사용자에게 그대로 보여 줘도 되는 오류 메시지를 담는다."""


# 모델마다 "무엇을 뽑을지"를 JSON 스키마로 적어 둔다.
# 화면에 없는 값은 문자열은 "", 숫자는 0으로 받는다.
def _schema(properties):
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


STRING = {"type": "string"}
INTEGER = {"type": "integer"}
BOOLEAN = {"type": "boolean"}

SCHEMAS = {
    "study": _schema(
        {
            "title": STRING,
            "category": STRING,
            "schedule": STRING,
            "place": STRING,
            "members": INTEGER,
            "capacity": INTEGER,
            "is_open": BOOLEAN,
            "description": STRING,
        }
    ),
    "post": _schema(
        {
            "study_title": STRING,
            "category": {"type": "string", "enum": ["notice", "question", "free", ""]},
            "title": STRING,
            "author_name": STRING,
            "content": STRING,
        }
    ),
    "comment": _schema(
        {
            "post_title": STRING,
            "author_name": STRING,
            "content": STRING,
        }
    ),
}

INSTRUCTIONS = {
    "study": (
        "스터디 모임 정보가 담긴 스크린샷이다. 화면에 보이는 내용으로 모임 정보를 채워라.\n"
        "- title: 모임 이름\n- category: 분야(예: 프로그래밍, 독서, 외국어)\n"
        "- schedule: 일정\n- place: 장소\n"
        "- members: 현재 인원 / capacity: 정원\n"
        "- is_open: 모집 중이면 true, 마감이면 false\n- description: 소개 글"
    ),
    "post": (
        "스터디 모임 게시판의 게시글 스크린샷이다. 화면에 보이는 게시글 하나를 읽어라.\n"
        "- study_title: 글이 속한 모임 이름 (화면에 없으면 빈 문자열)\n"
        "- category: 공지=notice, 질문=question, 자유=free 중 하나 "
        "(판단할 수 없으면 빈 문자열)\n"
        "- title: 제목 / author_name: 작성자 / content: 본문"
    ),
    "comment": (
        "스터디 모임 게시글에 달린 댓글 스크린샷이다. 댓글이 여러 개면 맨 위 댓글 하나만 읽어라.\n"
        "- post_title: 댓글이 달린 게시글 제목 (화면에 없으면 빈 문자열)\n"
        "- author_name: 댓글 작성자 / content: 댓글 내용"
    ),
}

COMMON_RULES = (
    "\n\n규칙: 화면에 실제로 보이는 내용만 옮겨 적어라. 없는 내용을 지어내지 마라. "
    "화면에서 찾을 수 없는 값은 문자열이면 빈 문자열(\"\"), 숫자면 0으로 둬라. "
    "글자는 화면에 적힌 그대로(한국어 포함) 옮겨라."
)


def extract_from_screenshot(kind, image_bytes, media_type):
    """스크린샷에서 값을 뽑아 dict로 돌려준다. kind는 "study" / "post" / "comment"."""
    if media_type not in ALLOWED_MEDIA_TYPES:
        raise ScreenshotError("PNG, JPG, GIF, WEBP 이미지만 올릴 수 있어요.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise ScreenshotError("이미지가 너무 커요. 5MB 이하로 올려 주세요.")

    instruction = INSTRUCTIONS[kind] + COMMON_RULES
    if kind == "post":
        titles = list(Study.objects.values_list("title", flat=True))
        if titles:
            instruction += "\n등록된 모임 이름: " + ", ".join(titles)

    client = anthropic.Anthropic()
    try:
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=4096,
            # 글자 읽기는 어려운 추론이 아니라서 effort를 낮춰 빠르고 싸게 쓴다.
            output_config={
                "effort": "low",
                "format": {"type": "json_schema", "schema": SCHEMAS[kind]},
            },
            # 안전 필터가 요청을 막으면 다른 모델이 대신 처리하도록 한다.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": base64.standard_b64encode(image_bytes).decode(),
                            },
                        },
                        {"type": "text", "text": instruction},
                    ],
                }
            ],
        )
    except TypeError:
        # API 키가 없으면 SDK가 TypeError를 낸다.
        raise ScreenshotError(
            "API 키가 설정되지 않았어요. 서버를 켠 터미널에서 ANTHROPIC_API_KEY를 설정해 주세요."
        )
    except anthropic.AuthenticationError:
        raise ScreenshotError("API 키가 올바르지 않아요. ANTHROPIC_API_KEY를 확인해 주세요.")
    except anthropic.RateLimitError:
        raise ScreenshotError("요청이 너무 많아요. 잠시 뒤에 다시 시도해 주세요.")
    except anthropic.APIConnectionError:
        raise ScreenshotError("Claude 서버에 연결하지 못했어요. 인터넷 연결을 확인해 주세요.")
    except anthropic.APIStatusError as e:
        raise ScreenshotError(f"Claude API 오류가 났어요: {e.message}")

    if response.stop_reason == "refusal":
        raise ScreenshotError("Claude가 이 이미지를 읽지 못했어요. 다른 스크린샷으로 시도해 주세요.")

    text = next((b.text for b in response.content if b.type == "text"), "")
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise ScreenshotError("Claude의 응답을 해석하지 못했어요. 다시 시도해 주세요.")


def to_admin_initial(kind, data):
    """뽑아 낸 값을 관리자 '추가' 화면의 초기값(dict)으로 바꾼다.

    모임/게시글 이름은 DB에서 찾아 번호(pk)로 바꾸고, 못 찾으면 비워 둔다.
    """
    if kind == "study":
        initial = {
            key: data[key]
            for key in ("title", "category", "schedule", "place", "description")
            if data.get(key)
        }
        for key in ("members", "capacity"):
            if data.get(key):
                initial[key] = data[key]
        # 체크박스는 "1"이면 켜짐, 빈 문자열이면 꺼짐으로 읽힌다.
        initial["is_open"] = "1" if data.get("is_open") else ""
        return initial

    if kind == "post":
        initial = {
            key: data[key]
            for key in ("category", "title", "author_name", "content")
            if data.get(key)
        }
        study = _find_by_title(Study, data.get("study_title"))
        if study:
            initial["study"] = study.pk
        return initial

    initial = {key: data[key] for key in ("author_name", "content") if data.get(key)}
    post = _find_by_title(Post, data.get("post_title"))
    if post:
        initial["post"] = post.pk
    return initial


def _find_by_title(model, title):
    """제목이 정확히 같은 것을 먼저, 없으면 제목에 포함된 것을 찾는다."""
    if not title:
        return None
    queryset = model.objects.all()
    return queryset.filter(title=title).first() or queryset.filter(title__icontains=title).first()
