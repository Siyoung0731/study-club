# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 사용자와 소통

- 나는 코딩 초보자야. 설명은 쉬운 한국어로 해 줘.

## 명령어

- 파이썬 실행은 `uv run`, 패키지 설치는 `uv add`를 사용해.

```bash
uv sync                                     # 의존성 설치
uv add <패키지>                              # 패키지 추가
uv run python manage.py check               # 설정/코드 점검
uv run python manage.py makemigrations      # 마이그레이션 파일 생성
uv run python manage.py migrate             # DB에 적용
uv run python manage.py test                # 전체 테스트
uv run python manage.py test studies.tests.클래스명.메서드명   # 테스트 하나만 실행
```

- 개발 서버(`uv run python manage.py runserver`)는 내가 두 번째 터미널에서 직접 켤게. 너는 서버를 켜지 말고, 확인이 필요하면 `uv run python manage.py check`를 실행하거나 내가 켜 둔 서버에 `curl`로 요청해.
- 린터는 아직 설정되어 있지 않아.

## 구조

- 이 프로젝트는 Django + HTMX 기반의 모던 모놀리스야. React 같은 별도 프론트엔드는 쓰지 않아.
- `config/`는 프로젝트 설정과 최상위 URL(`config/urls.py`), `studies/`는 기능을 담는 앱이야. DB는 SQLite(`db.sqlite3`)를 써.
- 공통 레이아웃은 `templates/base.html`에, 앱 템플릿은 `studies/templates/studies/` 아래에 둬.

아직 초기 상태라 아래 연결이 안 되어 있어. 관련 기능을 처음 만들 때 함께 설정하고, 끝난 항목은 여기서 지워 줘.

- `studies`가 `INSTALLED_APPS`에 없음 (등록해야 모델, 마이그레이션, 앱 템플릿이 인식됨)
- `TEMPLATES`의 `DIRS`가 비어 있음 (`BASE_DIR / "templates"`를 넣어야 `templates/base.html`을 찾음)
- `studies/urls.py`가 없고, `config/urls.py`에 `include()`로 연결되어 있지 않음
- HTMX가 아직 추가되지 않음

## 코드 규칙

- Django 6.1 기준으로 작성해. URL은 `path()`로 만들고, 뷰는 함수형 뷰로 만들어. 클래스형 뷰는 쓰지 마.
- 템플릿에서 주소는 직접 쓰지 말고 `{% url %}` 태그를 사용해.
- 모델을 바꾸면 마이그레이션 파일도 함께 만들고, 어떤 변경인지 설명해 줘.
- SQL을 직접 쓸 때는 반드시 파라미터 바인딩을 사용해.

## 보안

- `settings.py`의 `SECRET_KEY`는 개발 전용이야. 배포 설정이나 다른 파일에 복사하지 마. 운영용 키는 6장에서 새로 만들어 환경 변수에 둘 거야.

## Git

- 브랜치를 `main`에 합칠 때는 `git merge --no-ff`로 병합 커밋을 남겨.
