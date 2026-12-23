# 데이터 구조 (ERD)

`studies` 앱의 모델 3개가 DB에서 어떤 테이블이 되고, 서로 어떻게 연결되는지 정리한 문서예요.
기준은 `studies/models.py`예요.

이 문서는 두 구역으로 나뉘어요.

- **자동 구간** (`ERD:START` ~ `ERD:END` 사이): 다이어그램과 표예요. `studies/models.py`를 고치면 훅이 `uv run python manage.py make_erd`를 돌려서 저절로 다시 만들어요. 직접 고치면 다음 갱신 때 지워져요.
- **직접 쓰는 설명** (맨 아래): 코드만으로는 알 수 없는 설명이에요. 자동으로 안 바뀌니까 모델을 크게 바꿨을 때는 맞는 내용인지 눈으로 확인해 주세요.

<!-- ERD:START 여기부터 ERD:END 까지는 `uv run python manage.py make_erd`가 자동으로 만들어요. 직접 고치지 마세요. -->

## ER 다이어그램

```mermaid
erDiagram
    studies_study ||--o{ studies_post : "posts (CASCADE)"
    auth_user |o--o{ studies_post : "posts (SET_NULL)"
    studies_post ||--o{ studies_comment : "comments (CASCADE)"

    studies_study {
        integer id PK "자동 생성"
        varchar_100 title "모임 이름"
        varchar_50 category "분야"
        varchar_100 schedule "일정"
        varchar_100 place "장소"
        integer_unsigned members "현재 인원, 기본값 0"
        integer_unsigned capacity "정원"
        bool is_open "모집 중, 기본값 True"
        text description "소개, 비어 있어도 됨"
        datetime created_at "만든 시각, 처음 저장할 때 자동"
    }

    studies_post {
        integer id PK "자동 생성"
        bigint study_id FK "모임, studies_study.id 참조"
        varchar_10 category "분류, 선택지 notice / question / free, 기본값 free"
        varchar_200 title "제목"
        integer author_id FK "작성 회원, auth_user.id 참조, 비어 있어도 됨"
        varchar_150 author_name "작성자"
        text content "내용"
        bool is_pinned "상단 고정, 기본값 False"
        datetime created_at "작성 시각, 처음 저장할 때 자동"
        datetime updated_at "수정 시각, 저장할 때마다 자동"
    }

    studies_comment {
        integer id PK "자동 생성"
        bigint post_id FK "게시글, studies_post.id 참조"
        varchar_150 author_name "작성자"
        text content "내용"
        datetime created_at "작성 시각, 처음 저장할 때 자동"
    }
```

## 테이블과 모델 이름

| 모델 | 실제 테이블 이름 | 화면에 보이는 이름 | 기본 정렬 |
|---|---|---|---|
| `Study` | `studies_study` | 모임 | 없음 |
| `Post` | `studies_post` | 게시글 | -is_pinned, -created_at |
| `Comment` | `studies_comment` | 댓글 | created_at |

기본 정렬에서 `-`가 앞에 붙으면 큰 값부터(최신순)라는 뜻이에요.

## 관계와 on_delete

| 부모 | 자식 | 연결 열 | 종류 | on_delete | 부모를 지우면 |
|---|---|---|---|---|---|
| `studies_study` | `studies_post` | `study_id` | 1 : N (연결 필수) | `CASCADE` | 자식도 같이 삭제돼요 |
| `auth_user` | `studies_post` | `author_id` | 1 : N (연결 없이도 가능) | `SET_NULL` | 자식의 연결 열이 비워져요 (NULL) |
| `studies_post` | `studies_comment` | `post_id` | 1 : N (연결 필수) | `CASCADE` | 자식도 같이 삭제돼요 |

## 지우면 같이 지워지는 것 (CASCADE 기준)

| 지우는 것 | 같이 지워지는 것 |
|---|---|
| 모임(`studies_study`) | 게시글(`studies_post`), 댓글(`studies_comment`) |
| 게시글(`studies_post`) | 댓글(`studies_comment`) |
| 댓글(`studies_comment`) | 없음 |

## 코드에서 부르는 이름

| 하는 일 | 코드 |
|---|---|
| 모임에서 게시글 목록 | `study.posts.all()` |
| 게시글에서 모임 찾기 | `post.study` |
| 사용자에서 게시글 목록 | `user.posts.all()` |
| 게시글에서 사용자 찾기 | `post.author` |
| 게시글에서 댓글 목록 | `post.comments.all()` |
| 댓글에서 게시글 찾기 | `comment.post` |

<!-- ERD:END -->

## 직접 쓰는 설명

이 아래는 손으로 쓰는 구간이라 자동으로 바뀌지 않아요.

### CASCADE는 Django가 처리해요

SQL에는 `ON DELETE CASCADE`가 들어 있지 않고, `.delete()`를 부를 때 Django가 자식을 먼저 찾아서 지워요. 그래서 DB 도구(DB Browser 등)에서 SQL로 직접 모임을 지우면 연결된 게시글이 남을 수 있어요.

모임 하나를 지우면 게시글과 댓글까지 한꺼번에 사라지고 되돌릴 수 없어요. 삭제 기능을 만들 때는 확인 단계를 꼭 넣는 게 좋아요.

### 작성자는 사용자 계정이 아니에요

`author_name`은 로그인한 사용자가 아니라 글자로 적는 이름이라서 사용자 테이블과는 연결되지 않아요.

### 이름이 같은 `category` 열이 두 개 있어요

- `studies_study.category`(모임 분야)는 선택지 없이 자유롭게 쓰는 글자예요.
- `studies_post.category`(게시글 분류)는 `notice`(공지), `question`(질문), `free`(자유) 중 하나예요. 이 제한은 Django 폼과 관리자 화면에서 지켜지고, DB 자체에는 제약이 없어요.
