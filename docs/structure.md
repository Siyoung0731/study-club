# 프로젝트 구조

## 주소 표

어떤 주소로 요청이 오면 어떤 뷰가 일하고, 어떤 화면을 보여 주는지 정리한 표입니다. 주소 목록은 [studies/urls.py](../studies/urls.py), 뷰는 [studies/views.py](../studies/views.py)에 있고, 템플릿은 [studies/templates/studies/](../studies/templates/studies/) 아래에 있습니다. 회원가입·로그인·로그아웃은 `accounts` 앱([urls.py](../accounts/urls.py), [views.py](../accounts/views.py), [templates/accounts/](../accounts/templates/accounts/))이 맡습니다.

| 주소 | 요청 방법 | 뷰 | 템플릿 | 하는 일 |
| ---- | --------- | -- | ------ | ------- |
| `/` | GET | `home` | `home.html` | 홈 (모집 중인 모임 수 표시) |
| `/about/` | GET | `about` | `about.html` | 소개 |
| `/studies/` | GET | `study_list` | `study_list.html` | 모임 목록 (게시글 수 표시) |
| `/studies/<pk>/` | GET | `study_detail` | `study_detail.html` | 모임 상세와 게시글 목록 |
| `/studies/<pk>/posts/new/` | GET | `post_create` | `post_form.html` | 글쓰기 화면 |
| `/studies/<pk>/posts/new/` | POST | `post_create` | 성공: 글 상세로 이동<br/>실패: `post_form.html` | 글 저장 |
| `/posts/<pk>/` | GET | `post_detail` | `post_detail.html` | 글 상세와 댓글 |
| `/posts/<pk>/edit/` | GET | `post_edit` | `post_form.html` | 글 수정 화면 |
| `/posts/<pk>/edit/` | POST | `post_edit` | 성공: 글 상세로 이동<br/>실패: `post_form.html` | 수정 내용 저장 |
| `/posts/<pk>/delete/` | GET | `post_delete` | `post_confirm_delete.html` | 삭제 확인 화면 |
| `/posts/<pk>/delete/` | POST | `post_delete` | 모임 상세로 이동 | 글과 댓글 삭제 |
| `/posts/<pk>/comments/new/` | POST | `comment_create` | 성공: 글 상세로 이동<br/>실패: `post_detail.html`<br/>HTMX 성공: `partials/_comment.html`<br/>HTMX 실패: `partials/_comment_form.html` | 댓글 저장 |
| `/accounts/signup/` | GET | `signup` | `signup.html` | 회원가입 화면 |
| `/accounts/signup/` | POST | `signup` | 성공: 홈으로 이동<br/>실패: `signup.html` | 계정 저장 후 바로 로그인 |
| `/accounts/login/` | GET | `login_view` | `login.html` | 로그인 화면 |
| `/accounts/login/` | POST | `login_view` | 성공: `next` 주소(없으면 홈)로 이동<br/>실패: `login.html` | 로그인 |
| `/accounts/logout/` | POST | `logout_view` | 홈으로 이동 | 로그아웃 |

- `<pk>`는 번호입니다. `/studies/`로 시작하는 주소에서는 모임 번호, `/posts/`로 시작하는 주소에서는 글 번호입니다. 없는 번호면 404(페이지를 찾을 수 없음)가 나옵니다.
- **GET**은 화면을 보여 달라는 요청, **POST**는 입력한 내용을 보내 저장하거나 지워 달라는 요청입니다.
- 저장이나 삭제에 성공하면 화면을 바로 그리지 않고 다른 주소로 **이동**(redirect)시킵니다. 새로고침해도 같은 내용이 두 번 저장되지 않게 하기 위해서입니다.
- 댓글 주소에 GET으로 들어가면 405(허용하지 않는 방식)가 나옵니다.
- `next`는 로그인한 뒤에 돌아갈 주소입니다. 우리 사이트 밖의 주소가 들어 있으면 무시하고 홈으로 갑니다.
- 로그아웃 주소에 GET으로 들어가도 405가 나옵니다.
- 글쓰기·수정·삭제는 로그인해야 합니다. 로그인하지 않으면 로그인 화면으로 이동합니다.
- 글 수정·삭제는 작성자만 할 수 있습니다. 다른 회원이 들어가면 403(권한 없음)이 나옵니다. 작성자 칸(`author`)이 비어 있는 글은 아무도 수정·삭제할 수 없고, 관리자 페이지에서만 다룰 수 있습니다.
- 댓글 쓰기도 로그인해야 합니다. 로그인한 뒤에는 그 글 상세로 돌아옵니다. HTMX 요청에는 이동(302) 대신 200과 `HX-Redirect` 헤더를 보내 로그인 화면 전체로 보냅니다.
- **HTMX 요청**은 화면 전체를 새로고침하지 않고 필요한 HTML 조각만 받아 끼우는 요청입니다. 조각은 `partials/` 아래에 있고, 전체 화면도 같은 조각을 씁니다.
- 관리자 페이지(`/admin/`)는 Django가 만들어 주는 화면이라 표에서 뺐습니다. 무엇을 보여 줄지는 [studies/admin.py](../studies/admin.py)에서 정합니다.

## 파일이 맡은 일

| 파일 | 하는 일 |
| ---- | ------- |
| [studies/models.py](../studies/models.py) | 저장할 데이터의 모양: 모임(`Study`), 게시글(`Post`), 댓글(`Comment`). 자세한 그림은 [erd.md](erd.md) |
| [studies/forms.py](../studies/forms.py) | 입력 폼(`PostForm`, `CommentForm`)과 입력값 검사 (제목은 공백을 빼고 두 글자 이상) |
| [studies/views.py](../studies/views.py) | 요청을 받아 데이터를 꺼내거나 저장하고, 보여 줄 화면을 고르기 |
| [studies/urls.py](../studies/urls.py) | 주소와 뷰를 짝짓기 |
| [studies/templates/studies/](../studies/templates/studies/) | 화면(HTML). `post_form.html`은 글쓰기와 글 수정에서 함께 씀 |
| [templates/base.html](../templates/base.html) | 모든 화면이 함께 쓰는 뼈대 |
| [accounts/](../accounts/) | 회원가입·로그인·로그아웃 앱. 계정은 Django에 들어 있는 `User` 모델에, 입력값 검사는 `UserCreationForm`과 `AuthenticationForm`에 맡김 |

## `/studies/` 화면이 나오기까지

브라우저 주소창에 `http://127.0.0.1:8000/studies/`를 입력했을 때, 어떤 파일이 어떤 순서로 일하는지 정리한 문서입니다.

### 먼저: 서버를 켤 때 한 번만 일어나는 일

`uv run python manage.py runserver`를 실행하면, 브라우저가 접속하기 **전에** 파이썬이 필요한 파일들을 미리 읽어 둡니다.

1. [manage.py](../manage.py): 설정 파일이 `config.settings`라고 알려 주고 Django 명령을 실행합니다.
2. [config/settings.py](../config/settings.py): 설치된 앱, 미들웨어, 템플릿 위치 같은 설정을 읽습니다.
3. [studies/apps.py](../studies/apps.py), [studies/models.py](../studies/models.py): `studies` 앱을 등록합니다. 이때 [studies/admin.py](../studies/admin.py)도 읽어 관리자 페이지를 준비합니다.
4. [config/urls.py](../config/urls.py) → [studies/urls.py](../studies/urls.py) → [studies/views.py](../studies/views.py): 서버를 켜면서 하는 자동 점검 중에 주소 목록과 뷰를 읽습니다.
5. [config/wsgi.py](../config/wsgi.py): 요청을 받아 Django에 넘겨주는 "입구"(`application`)를 만듭니다.

그래서 요청이 들어올 때마다 파이썬 파일을 처음부터 다시 읽는 것은 아닙니다. 메모리에 올려 둔 함수가 아래 순서로 **실행**됩니다.

### 요청이 들어올 때의 흐름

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
    participant DB as db.sqlite3

    B->>W: GET /studies/
    W->>M: 요청 전달
    Note over M: 위에서 아래 순서로 통과
    M->>CU: 이 주소는 누가 담당해?
    CU->>SU: include("studies.urls")
    SU-->>M: "studies/"는 views.study_list 담당
    M->>V: study_list(request) 실행
    Note over V: 가져올 방법만 정해 둠<br/>(아직 DB를 조회하지 않음)
    V->>T: render()로 템플릿 요청
    T->>BA: extends "base.html"
    Note over BA: 뼈대를 위에서부터 그리면서<br/>title, content 칸은 study_list.html 내용으로 채움
    T->>DB: content 칸에서 모임 목록이 처음 필요할 때 조회
    DB-->>T: 모임과 게시글 수
    BA-->>V: 완성된 HTML
    V-->>M: HttpResponse 반환
    Note over M: 아래에서 위 순서로 통과
    M-->>W: 응답 전달
    W-->>B: 200 OK + HTML
    Note over B: 화면 표시
```

### 단계별 설명

그림의 번호와 같은 순서입니다. (주소를 찾고 뷰를 부르는 일은 실제로는 Django 내부 코드가 해 주는데, 그림에서는 우리 프로젝트 파일 위주로 간단히 나타냈습니다.)

| 번호 | 파일 | 하는 일 |
| ---- | ---- | ------- |
| 1 | (브라우저) | 서버에 "`/studies/` 페이지를 주세요"라고 요청합니다. |
| 2 | [config/wsgi.py](../config/wsgi.py) | 개발 서버가 받은 요청을 Django에 넘깁니다. |
| 3 | [config/settings.py](../config/settings.py) | 요청이 `MIDDLEWARE`에 적힌 검문소들을 위에서부터 차례로 지나간 뒤, 주소 담당을 찾기 시작합니다. |
| 4 | [config/urls.py](../config/urls.py) | `ROOT_URLCONF` 설정에 따라 가장 먼저 보는 주소 목록입니다. `admin/`은 맞지 않고, `""`가 맞아서 `studies` 앱으로 넘깁니다. |
| 5 | [studies/urls.py](../studies/urls.py) | `path("studies/", views.study_list, name="study_list")`가 일치합니다. |
| 6 | [studies/views.py](../studies/views.py) | `study_list` 함수가 실행됩니다. |
| 7 | [studies/views.py](../studies/views.py) | `Study.objects.annotate(...)`로 "모임마다 게시글 수를 세어 번호순으로"라고 정한 뒤, `render()`에 템플릿 이름과 함께 넘깁니다. |
| 8 | [study_list.html](../studies/templates/studies/study_list.html) | 첫 줄의 `{% extends "base.html" %}`를 보고 뼈대 파일을 찾습니다. |
| 9 | [base.html](../templates/base.html) | 머리말·메뉴·꼬리말을 그리고, 빈칸(`block`)에는 `study_list.html`의 내용을 넣기 시작합니다. |
| 10 | [study_list.html](../studies/templates/studies/study_list.html) | `{{ studies\|length }}`처럼 목록이 처음 필요한 순간, Django가 DB에 조회를 요청합니다. 가져온 모임은 `{% for %}`로 하나씩 그립니다. |
| 11 | `db.sqlite3` | 모임 목록과 게시글 수를 돌려줍니다. |
| 12 | [studies/views.py](../studies/views.py) | 완성된 HTML을 `HttpResponse`(응답 상자)에 담아 돌려줍니다. |
| 13 | [config/settings.py](../config/settings.py) | 응답이 미들웨어를 거꾸로(아래에서 위로) 지나갑니다. |
| 14 | (개발 서버) | 브라우저에 응답을 보냅니다. |

### 알아 두면 좋은 점

- **미들웨어**는 모든 요청과 응답이 거쳐 가는 검문소입니다. 보안 헤더 추가, 로그인 사용자 확인 같은 공통 작업을 합니다.
- **템플릿 찾는 순서**: Django는 먼저 [templates/](../templates/) 폴더를 보고, 없으면 각 앱의 `templates/` 폴더를 봅니다. 그래서 `base.html`은 앞쪽에서, `studies/study_list.html`은 `studies/templates/`에서 찾습니다.
- **메뉴 링크**: `base.html`의 `{% url 'studies:about' %}`는 `urls.py`의 이름을 보고 실제 주소(`/about/`)로 바꿔 줍니다.
- **데이터베이스**: 모임·게시글·댓글은 `db.sqlite3`에 저장됩니다. 뷰에서는 SQL을 직접 쓰지 않고 모델(`Study.objects` 등)을 통해 꺼냅니다.
- **폼 보안**: 저장·삭제하는 폼에는 `{% csrf_token %}`이 들어 있습니다. 다른 사이트에서 몰래 보낸 요청을 미들웨어가 걸러 내기 위한 값입니다.
- **끝의 `/`를 빼면**: `/studies`로 접속하면 Django가 `/studies/`로 다시 안내(301)한 뒤 위 흐름이 진행됩니다.
