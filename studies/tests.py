from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.test import RequestFactory, TestCase
from django.urls import reverse

from . import views
from .models import Comment, Post, Study

# 테스트용 계정은 만들지 않는다(CLAUDE.md). 아래 회원은 저장하지 않는 메모리 속 객체라
# DB에 남지 않는다. 그래서 self.client로 로그인하는 대신 request.user에 넣고 뷰를 직접 부른다.
MEMBER = User(pk=1, username="member")
OTHER = User(pk=2, username="other")


HTMX = {"HX-Request": "true"}


def call_view(view, pk, user=MEMBER, data=None, headers=None):
    """user로 로그인한 요청을 뷰에 보낸다. data가 있으면 POST, 없으면 GET."""
    factory = RequestFactory()
    if data is None:
        request = factory.get("/", headers=headers)
    else:
        request = factory.post("/", data, headers=headers)
    request.user = user
    return view(request, pk=pk)


def written_by(user):
    """뷰가 읽어 온 글의 작성자를 메모리에서만 user로 바꾼다."""

    def fake(*args, **kwargs):
        post = get_object_or_404(*args, **kwargs)
        post.author_id = user.pk
        return post

    return patch("studies.views.get_object_or_404", fake)


class StudyDetailTests(TestCase):
    def setUp(self):
        self.study = Study.objects.create(
            title="파이썬 첫걸음",
            category="프로그래밍",
            schedule="매주 화요일 저녁 7시",
            place="온라인(Zoom)",
            members=5,
            capacity=8,
            description="파이썬 기초를 함께 공부해요.",
        )

    def test_상세_페이지에_모임_정보가_보인다(self):
        response = self.client.get(reverse("studies:study_detail", args=[self.study.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "파이썬 첫걸음")
        self.assertContains(response, "온라인(Zoom)")
        self.assertContains(response, "5 / 8")

    def test_상세_페이지에_게시글과_댓글_수가_보인다(self):
        post = Post.objects.create(
            study=self.study,
            category=Post.Category.NOTICE,
            title="첫 모임 안내",
            author_name="운영자",
            content="이번 주 화요일에 만나요.",
        )
        Comment.objects.create(post=post, author_name="민수", content="참석합니다")
        Comment.objects.create(post=post, author_name="지은", content="저도요")

        response = self.client.get(reverse("studies:study_detail", args=[self.study.pk]))
        self.assertContains(response, "첫 모임 안내")
        self.assertContains(response, "공지")
        self.assertContains(response, "운영자")
        self.assertContains(response, "<td>2</td>", html=True)

    def test_게시글이_없으면_안내_문구가_보인다(self):
        response = self.client.get(reverse("studies:study_detail", args=[self.study.pk]))
        self.assertContains(response, "아직 글이 없습니다")

    def test_다른_모임의_게시글은_보이지_않는다(self):
        other = Study.objects.create(title="독서 모임", category="독서", capacity=10)
        Post.objects.create(
            study=other, title="다른 모임 글", author_name="누군가", content="내용"
        )
        response = self.client.get(reverse("studies:study_detail", args=[self.study.pk]))
        self.assertNotContains(response, "다른 모임 글")

    def test_게시글_링크가_상세로_연결된다(self):
        post = Post.objects.create(
            study=self.study, title="링크 확인", author_name="운영자", content="내용"
        )
        response = self.client.get(reverse("studies:study_detail", args=[self.study.pk]))
        self.assertContains(
            response, reverse("studies:post_detail", args=[post.pk])
        )

    def test_없는_모임은_404(self):
        response = self.client.get(reverse("studies:study_detail", args=[9999]))
        self.assertEqual(response.status_code, 404)

    def test_목록에서_상세로_가는_링크가_있다(self):
        response = self.client.get(reverse("studies:study_list"))
        self.assertContains(
            response, reverse("studies:study_detail", args=[self.study.pk])
        )


class PostDetailTests(TestCase):
    def setUp(self):
        self.study = Study.objects.create(title="파이썬 첫걸음", category="프로그래밍", capacity=8)
        self.post = Post.objects.create(
            study=self.study,
            category=Post.Category.QUESTION,
            title="변수가 뭔가요?",
            author_name="민수",
            content="변수 개념이 헷갈려요.",
        )

    def url(self, post_pk=None):
        return reverse("studies:post_detail", args=[post_pk or self.post.pk])

    def test_글_내용과_댓글이_보인다(self):
        Comment.objects.create(post=self.post, author_name="지은", content="상자라고 생각해 보세요")
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "변수가 뭔가요?")
        self.assertContains(response, "질문")
        self.assertContains(response, "변수 개념이 헷갈려요.")
        self.assertContains(response, "상자라고 생각해 보세요")
        self.assertContains(response, "댓글 1개")

    def test_댓글이_없으면_안내_문구가_보인다(self):
        response = self.client.get(self.url())
        self.assertContains(response, "아직 댓글이 없습니다")

    def test_없는_글은_404(self):
        self.assertEqual(self.client.get(self.url(post_pk=9999)).status_code, 404)

    def test_내용의_줄바꿈이_화면에_보인다(self):
        self.post.content = "첫째 줄\n둘째 줄"
        self.post.save()
        response = self.client.get(self.url())
        self.assertContains(response, "첫째 줄<br>둘째 줄")


class StudyListTests(TestCase):
    def test_번호순으로_정렬되고_게시글_수가_보인다(self):
        a = Study.objects.create(title="가 모임", category="x", capacity=5)
        b = Study.objects.create(title="나 모임", category="x", capacity=5)
        for i in range(2):
            Post.objects.create(study=a, title=f"글{i}", author_name="x", content="x")
        response = self.client.get(reverse("studies:study_list"))
        self.assertEqual(list(response.context["studies"]), [a, b])
        self.assertEqual(response.context["studies"][0].post_count, 2)
        self.assertEqual(response.context["studies"][1].post_count, 0)
        self.assertContains(response, "게시글: 2개")


class PostOrderTests(TestCase):
    def test_최신순이고_시각이_같으면_번호가_큰_글이_먼저(self):
        from django.utils import timezone

        study = Study.objects.create(title="모임", category="x", capacity=5)
        old = Post.objects.create(study=study, title="옛글", author_name="x", content="x")
        p1 = Post.objects.create(study=study, title="같은1", author_name="x", content="x")
        p2 = Post.objects.create(study=study, title="같은2", author_name="x", content="x")
        now = timezone.now()
        Post.objects.filter(pk=old.pk).update(created_at=now - timezone.timedelta(days=1))
        Post.objects.filter(pk__in=[p1.pk, p2.pk]).update(created_at=now)
        response = self.client.get(reverse("studies:study_detail", args=[study.pk]))
        self.assertEqual(list(response.context["posts"]), [p2, p1, old])

    def test_고정_글은_오래됐어도_먼저(self):
        from django.utils import timezone

        study = Study.objects.create(title="모임", category="x", capacity=5)
        pinned = Post.objects.create(
            study=study, title="고정글", author_name="x", content="x", is_pinned=True
        )
        new = Post.objects.create(study=study, title="새글", author_name="x", content="x")
        Post.objects.filter(pk=pinned.pk).update(
            created_at=timezone.now() - timezone.timedelta(days=1)
        )
        response = self.client.get(reverse("studies:study_detail", args=[study.pk]))
        self.assertEqual(list(response.context["posts"]), [pinned, new])
        # 고정 글 제목 앞에만 📌가 붙는다.
        self.assertContains(response, "📌 고정글")
        self.assertNotContains(response, "📌 새글")
        # 모델의 기본 정렬도 같은 순서여야 한다.
        self.assertEqual(list(Post.objects.all()), [pinned, new])


class PostCreateTests(TestCase):
    def setUp(self):
        self.study = Study.objects.create(title="파이썬 첫걸음", category="프로그래밍", capacity=8)
        self.url = reverse("studies:post_create", args=[self.study.pk])
        self.data = {
            "category": Post.Category.QUESTION,
            "title": "질문 있어요",
            "content": "변수가 뭔가요?",
        }

    def create(self, data=None):
        return call_view(views.post_create, self.study.pk, data=data)

    def forget_authors(self):
        # MEMBER는 DB에 없는 회원이라, 테스트가 끝날 때의 외래 키 검사 전에 비운다.
        Post.objects.update(author=None)

    def test_GET은_작성자_칸이_없는_빈_폼을_보여_준다(self):
        response = self.create()
        self.assertContains(response, "<h1>글쓰기</h1>", html=True)
        self.assertContains(response, 'name="title"')
        self.assertNotContains(response, 'name="author')

    def test_주소의_모임과_로그인한_회원으로_저장한다(self):
        other = Study.objects.create(title="독서 모임", category="독서", capacity=10)
        # 모임과 작성자 값을 몰래 보내도 무시한다.
        forged = {"study": other.pk, "author": OTHER.pk, "author_name": "남의이름"}
        response = self.create({**self.data, **forged})
        post = Post.objects.get()
        self.assertEqual(post.study, self.study)
        self.assertEqual(post.author_id, MEMBER.pk)
        self.assertEqual(post.author_name, "member")
        self.assertRedirects(
            response,
            reverse("studies:post_detail", args=[post.pk]),
            fetch_redirect_response=False,
        )
        self.forget_authors()

    def test_제목이_짧으면_저장하지_않고_입력값과_오류를_보여_준다(self):
        for title in ["가", " 가 ", "   "]:
            response = self.create({**self.data, "title": title})
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'class="errorlist"')
            self.assertContains(response, "변수가 뭔가요?")
        self.assertEqual(Post.objects.count(), 0)

    def test_두_글자_제목은_통과한다(self):
        self.create({**self.data, "title": "가 나"})
        self.assertEqual(Post.objects.count(), 1)
        self.forget_authors()

    def test_없는_모임은_404(self):
        for data in [None, self.data]:
            with self.assertRaises(Http404):
                call_view(views.post_create, 9999, data=data)

    def test_비회원은_로그인_화면으로_가고_저장되지_않는다(self):
        expected = f"{reverse('accounts:login')}?next={self.url}"
        self.assertRedirects(self.client.get(self.url), expected)
        self.assertRedirects(self.client.post(self.url, self.data), expected)
        self.assertEqual(Post.objects.count(), 0)

    def test_모임_상세에_글쓰기_버튼이_있다(self):
        response = self.client.get(reverse("studies:study_detail", args=[self.study.pk]))
        self.assertContains(response, self.url)


class PostEditDeleteTests(TestCase):
    def setUp(self):
        self.study = Study.objects.create(title="파이썬 첫걸음", category="프로그래밍", capacity=8)
        # 저장된 글의 작성자는 비어 있다. 작성자가 있는 상황은 written_by()로 만든다.
        self.post = Post.objects.create(
            study=self.study, title="원래 제목", author_name="민수", content="원래 내용"
        )
        Comment.objects.create(post=self.post, author_name="지은", content="댓글1")
        Comment.objects.create(post=self.post, author_name="지은", content="댓글2")
        self.detail_url = reverse("studies:post_detail", args=[self.post.pk])
        self.edit_url = reverse("studies:post_edit", args=[self.post.pk])
        self.delete_url = reverse("studies:post_delete", args=[self.post.pk])
        self.data = {
            "category": Post.Category.NOTICE,
            "title": "고친 제목",
            "content": "고친 내용",
        }

    def edit(self, user=MEMBER, data=None):
        return call_view(views.post_edit, self.post.pk, user, data)

    def delete(self, user=MEMBER, data=None):
        return call_view(views.post_delete, self.post.pk, user, data)

    def assert_post_untouched(self):
        self.assertEqual(Post.objects.get().title, "원래 제목")
        self.assertEqual(Comment.objects.count(), 2)

    def test_작성자의_수정_화면에_기존_값이_채워져_있다(self):
        with written_by(MEMBER):
            response = self.edit()
        self.assertContains(response, "<h1>글 수정</h1>", html=True)
        self.assertContains(response, "원래 제목")
        self.assertContains(response, "원래 내용")

    def test_작성자가_저장하면_같은_글이_바뀌고_상세로_간다(self):
        with written_by(MEMBER):
            response = self.edit(data=self.data)
        self.assertRedirects(response, self.detail_url, fetch_redirect_response=False)
        self.assertEqual(Post.objects.get().title, "고친 제목")
        # MEMBER는 DB에 없는 회원이라, 테스트가 끝날 때의 외래 키 검사 전에 비운다.
        Post.objects.update(author=None)

    def test_검사에_실패하면_저장하지_않는다(self):
        with written_by(MEMBER):
            response = self.edit(data={**self.data, "title": "가"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="errorlist"')
        self.assert_post_untouched()

    def test_작성자의_삭제_GET은_지우지_않고_댓글_수를_알려_준다(self):
        with written_by(MEMBER):
            response = self.delete()
        self.assertContains(response, "정말 삭제할까요?")
        self.assertContains(response, "댓글 2개")
        self.assert_post_untouched()

    def test_작성자의_삭제_POST는_지우고_모임_상세로_간다(self):
        with written_by(MEMBER):
            response = self.delete(data={})
        self.assertRedirects(
            response,
            reverse("studies:study_detail", args=[self.study.pk]),
            fetch_redirect_response=False,
        )
        self.assertEqual(Post.objects.count(), 0)
        self.assertEqual(Comment.objects.count(), 0)

    def test_다른_회원은_수정도_삭제도_403(self):
        with written_by(MEMBER):
            for view, data in [
                (self.edit, None),
                (self.edit, self.data),
                (self.delete, None),
                (self.delete, {}),
            ]:
                with self.subTest(view=view.__name__, data=data):
                    with self.assertRaises(PermissionDenied):
                        view(OTHER, data)
        self.assert_post_untouched()

    def test_작성자가_빈_글은_어떤_회원도_수정_삭제할_수_없다(self):
        for view, data in [
            (self.edit, None),
            (self.edit, self.data),
            (self.delete, None),
            (self.delete, {}),
        ]:
            with self.subTest(view=view.__name__, data=data):
                with self.assertRaises(PermissionDenied):
                    view(MEMBER, data)
        self.assert_post_untouched()

    def test_비회원은_로그인_화면으로_가고_바뀌지_않는다(self):
        for url in [self.edit_url, self.delete_url]:
            expected = f"{reverse('accounts:login')}?next={url}"
            self.assertRedirects(self.client.get(url), expected)
            self.assertRedirects(self.client.post(url, self.data), expected)
        self.assert_post_untouched()

    def test_상세의_수정_삭제_링크는_작성자에게만_보인다(self):
        with written_by(MEMBER):
            response = call_view(views.post_detail, self.post.pk, MEMBER)
            self.assertContains(response, self.edit_url)
            self.assertContains(response, self.delete_url)

            response = call_view(views.post_detail, self.post.pk, OTHER)
            self.assertNotContains(response, self.edit_url)
            self.assertNotContains(response, self.delete_url)

    def test_작성자가_빈_글에는_링크가_아무에게도_안_보인다(self):
        for response in [
            self.client.get(self.detail_url),  # 비회원
            call_view(views.post_detail, self.post.pk, MEMBER),
        ]:
            self.assertNotContains(response, self.edit_url)
            self.assertNotContains(response, self.delete_url)

    def test_없는_글은_404(self):
        for view in [views.post_edit, views.post_delete]:
            for data in [None, {}]:
                with self.assertRaises(Http404):
                    call_view(view, 9999, data=data)


class CommentCreateTests(TestCase):
    def setUp(self):
        study = Study.objects.create(title="모임", category="x", capacity=5)
        self.post = Post.objects.create(
            study=study, title="글 제목", author_name="민수", content="글 내용"
        )
        self.url = reverse("studies:comment_create", args=[self.post.pk])
        self.detail_url = reverse("studies:post_detail", args=[self.post.pk])
        self.login_url = f"{reverse('accounts:login')}?next={self.detail_url}"
        self.data = {"content": "좋은 글이에요"}

    def create(self, data=None, headers=None):
        data = self.data if data is None else data
        return call_view(views.comment_create, self.post.pk, data=data, headers=headers)

    def test_상세의_댓글_폼은_HTMX로_목록_끝에_붙인다(self):
        response = self.client.get(self.detail_url)
        self.assertFalse(response.context["comment_form"].is_bound)
        self.assertTemplateUsed(response, "studies/partials/_comment_form.html")
        self.assertContains(response, 'id="comment-list"')
        self.assertContains(response, 'id="comment-form"')
        self.assertContains(response, f'action="{self.url}"')
        self.assertContains(response, f'hx-post="{self.url}"')
        self.assertContains(response, 'hx-target="#comment-list"')
        self.assertContains(response, 'hx-swap="beforeend"')
        self.assertContains(response, 'rows="3"')
        self.assertNotContains(response, 'name="author_name"')

    def test_상세의_댓글_목록은_댓글_조각을_쓴다(self):
        Comment.objects.create(post=self.post, author_name="지은", content="저도요")
        response = self.client.get(self.detail_url)
        self.assertTemplateUsed(response, "studies/partials/_comment.html")

    def test_일반_요청은_저장하고_상세로_간다(self):
        # 작성자 이름을 몰래 보내도 무시한다.
        response = self.create({**self.data, "author_name": "남의이름"})
        self.assertRedirects(response, self.detail_url, fetch_redirect_response=False)
        comment = Comment.objects.get()
        self.assertEqual(comment.post, self.post)
        self.assertEqual(comment.author_name, "member")

    def test_HTMX_요청은_새_댓글_조각만_돌려준다(self):
        Comment.objects.create(post=self.post, author_name="지은", content="예전 댓글")
        response = self.create(headers=HTMX)
        self.assertContains(response, "좋은 글이에요")
        self.assertContains(response, "member")
        self.assertContains(response, "<article>", count=1)
        self.assertNotContains(response, "예전 댓글")
        self.assertNotContains(response, "<html")
        self.assertNotIn("HX-Retarget", response.headers)
        self.assertIn("HX-Request", response.headers["Vary"])

    def test_일반_요청이_실패하면_상세에_오류를_보여_준다(self):
        response = self.create({"content": "   "})
        self.assertContains(response, 'class="errorlist"')
        self.assertContains(response, "글 내용")
        self.assertEqual(Comment.objects.count(), 0)

    def test_HTMX_요청이_실패하면_폼_조각으로_폼_자리를_바꾼다(self):
        response = self.create({"content": "   "}, headers=HTMX)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="comment-form"')
        self.assertContains(response, 'class="errorlist"')
        self.assertNotContains(response, "<html")
        self.assertEqual(response.headers["HX-Retarget"], "#comment-form")
        self.assertEqual(response.headers["HX-Reswap"], "outerHTML")
        self.assertEqual(Comment.objects.count(), 0)

    def test_비회원의_일반_요청은_로그인_화면으로_간다(self):
        response = self.client.post(self.url, self.data)
        self.assertRedirects(response, self.login_url)
        self.assertEqual(Comment.objects.count(), 0)

    def test_비회원의_HTMX_요청은_HX_Redirect로_보낸다(self):
        response = self.client.post(self.url, self.data, headers=HTMX)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["HX-Redirect"], self.login_url)
        self.assertEqual(response.content, b"")
        self.assertEqual(Comment.objects.count(), 0)

    def test_GET은_405(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_없는_글은_404(self):
        with self.assertRaises(Http404):
            call_view(views.comment_create, 9999, data=self.data)
