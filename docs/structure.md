# `/studies/` 화면이 나오기까지

브라우저 주소창에 `http://127.0.0.1:8000/studies/`를 입력했을 때, 어떤 파일이 어떤 순서로 일하는지 정리한 문서입니다.

## 먼저: 서버를 켤 때 한 번만 일어나는 일

`uv run python manage.py runserver`를 실행하면, 브라우저가 접속하기 **전에** 파이썬이 필요한 파일들을 미리 읽어 둡니다.

1. [manage.py](../manage.py): 설정 파일이 `config.settings`라고 알려 주고 Django 명령을 실행합니다.
2. [config/settings.py](../config/settings.py): 설치된 앱, 미들웨어, 템플릿 위치 같은 설정을 읽습니다.
3. [studies/apps.py](../studies/apps.py), [studies/models.py](../studies/models.py): `studies` 앱을 등록합니다.
4. [config/urls.py](../config/urls.py) → [studies/urls.py](../studies/urls.py) → [studies/views.py](../studies/views.py): 서버를 켜면서 하는 자동 점검 중에 주소 목록과 뷰를 읽습니다.
5. [config/wsgi.py](../config/wsgi.py): 요청을 받아 Django에 넘겨주는 "입구"(`application`)를 만듭니다.

그래서 요청이 들어올 때마다 파이썬 파일을 처음부터 다시 읽는 것은 아닙니다. 메모리에 올려 둔 함수가 아래 순서로 **실행**됩니다.

## 요청이 들어올 때의 흐름

```mermaid
sequenceDiagram
    autonumber
    actor B as 브라우저
    participant W as runserver<br/>config/wsgi.py
    participant M as 미들웨어<br/>(config/settings.py에 목록)
    participant CU as config/urls.py
    participant SU as studies/urls.py
    participant V as studies/views.py
    participant T as studies/templates/studies/<br/>study_list.html
    participant BA as templates/base.html

    B->>W: GET /studies/
    W->>M: 요청 전달
    Note over M: 위에서 아래 순서로 통과
    M->>CU: 이 주소는 누가 담당해?
    CU->>SU: include("studies.urls")
    SU-->>M: "studies/"는 views.study_list 담당
    M->>V: study_list(request) 실행
    Note over V: STUDIES 목록 준비 (DB 사용 안 함)
    V->>T: render()로 템플릿 요청
    T->>BA: extends "base.html"
    Note over BA: 뼈대를 위에서부터 그리면서<br/>title, content 칸은 study_list.html 내용으로 채움
    BA-->>V: 완성된 HTML
    V-->>M: HttpResponse 반환
    Note over M: 아래에서 위 순서로 통과
    M-->>W: 응답 전달
    W-->>B: 200 OK + HTML
    Note over B: 화면 표시
```

## 단계별 설명

그림의 번호와 같은 순서입니다. (주소를 찾고 뷰를 부르는 일은 실제로는 Django 내부 코드가 해 주는데, 그림에서는 우리 프로젝트 파일 위주로 간단히 나타냈습니다.)

| 번호 | 파일                                                           | 하는 일                                                                                                                           |
| ---- | -------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| 1    | (브라우저)                                                     | 서버에 "`/studies/` 페이지를 주세요"라고 요청합니다.                                                                            |
| 2    | [config/wsgi.py](../config/wsgi.py)                             | 개발 서버가 받은 요청을 Django에 넘깁니다.                                                                                        |
| 3    | [config/settings.py](../config/settings.py)                     | 요청이 `MIDDLEWARE`에 적힌 검문소들을 위에서부터 차례로 지나간 뒤, 주소 담당을 찾기 시작합니다.                                 |
| 4    | [config/urls.py](../config/urls.py)                             | `ROOT_URLCONF` 설정에 따라 가장 먼저 보는 주소 목록입니다. `admin/`은 맞지 않고, `""`가 맞아서 `studies` 앱으로 넘깁니다. |
| 5    | [studies/urls.py](../studies/urls.py)                           | `path("studies/", views.study_list, name="study_list")`가 일치합니다.                                                           |
| 6    | [studies/views.py](../studies/views.py)                         | `study_list` 함수가 실행됩니다.                                                                                                 |
| 7    | [studies/views.py](../studies/views.py)                         | `render()`에 템플릿 이름과 `{"studies": STUDIES}` 데이터를 넘깁니다.                                                          |
| 8    | [study_list.html](../studies/templates/studies/study_list.html) | 첫 줄의 `{% extends "base.html" %}`를 보고 뼈대 파일을 찾습니다.                                                                |
| 9    | [base.html](../templates/base.html)                             | 머리말·메뉴·꼬리말을 그리고, 빈칸(`block`)에는 `study_list.html`의 내용을 넣습니다. 모임마다 `{% for %}`로 반복합니다.    |
| 10   | [studies/views.py](../studies/views.py)                         | 완성된 HTML을 `HttpResponse`(응답 상자)에 담아 돌려줍니다.                                                                      |
| 11   | [config/settings.py](../config/settings.py)                     | 응답이 미들웨어를 거꾸로(아래에서 위로) 지나갑니다.                                                                               |
| 12   | (개발 서버)                                                    | 브라우저에 응답을 보냅니다.                                                                                                       |

## 알아 두면 좋은 점

- **미들웨어**는 모든 요청과 응답이 거쳐 가는 검문소입니다. 보안 헤더 추가, 로그인 사용자 확인 같은 공통 작업을 합니다.
- **템플릿 찾는 순서**: Django는 먼저 [templates/](../templates/) 폴더를 보고, 없으면 각 앱의 `templates/` 폴더를 봅니다. 그래서 `base.html`은 앞쪽에서, `studies/study_list.html`은 `studies/templates/`에서 찾습니다.
- **메뉴 링크**: `base.html`의 `{% url 'studies:about' %}`는 `urls.py`의 이름을 보고 실제 주소(`/about/`)로 바꿔 줍니다.
- **데이터베이스**: 지금 이 페이지는 `db.sqlite3`를 조회하지 않습니다. 모임 데이터가 `views.py`의 `STUDIES` 목록에 직접 적혀 있기 때문입니다.
- **끝의 `/`를 빼면**: `/studies`로 접속하면 Django가 `/studies/`로 다시 안내(301)한 뒤 위 흐름이 진행됩니다.
