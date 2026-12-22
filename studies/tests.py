from django.test import TestCase
from django.urls import reverse

from .models import Comment, Post, Study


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
            "author_name": "민수",
            "content": "변수가 뭔가요?",
        }

    def test_GET은_빈_폼을_보여_준다(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "studies/post_form.html")
        self.assertFalse(response.context["form"].is_bound)

    def test_통과하면_주소의_모임에_저장하고_상세로_간다(self):
        other = Study.objects.create(title="독서 모임", category="독서", capacity=10)
        # study 값을 몰래 보내도 주소의 번호가 쓰인다.
        response = self.client.post(self.url, {**self.data, "study": other.pk})
        post = Post.objects.get()
        self.assertEqual(post.study, self.study)
        self.assertRedirects(response, reverse("studies:post_detail", args=[post.pk]))

    def test_제목이_짧으면_저장하지_않고_입력값과_오류를_보여_준다(self):
        for title in ["가", " 가 ", "   "]:
            response = self.client.post(self.url, {**self.data, "title": title})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].errors["title"])
            self.assertContains(response, "변수가 뭔가요?")
        self.assertEqual(Post.objects.count(), 0)

    def test_두_글자_제목은_통과한다(self):
        self.client.post(self.url, {**self.data, "title": "가 나"})
        self.assertEqual(Post.objects.count(), 1)

    def test_없는_모임은_404(self):
        url = reverse("studies:post_create", args=[9999])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, self.data).status_code, 404)

    def test_모임_상세에_글쓰기_버튼이_있다(self):
        response = self.client.get(reverse("studies:study_detail", args=[self.study.pk]))
        self.assertContains(response, self.url)


class PostEditDeleteTests(TestCase):
    def setUp(self):
        self.study = Study.objects.create(title="파이썬 첫걸음", category="프로그래밍", capacity=8)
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
            "author_name": "민수",
            "content": "고친 내용",
        }

    def test_수정_화면에_기존_값이_채워져_있다(self):
        response = self.client.get(self.edit_url)
        self.assertContains(response, "<h1>글 수정</h1>", html=True)
        self.assertContains(response, "원래 제목")
        self.assertContains(response, "원래 내용")

    def test_저장하면_같은_글이_바뀌고_상세로_간다(self):
        response = self.client.post(self.edit_url, self.data)
        self.assertRedirects(response, self.detail_url)
        self.assertEqual(Post.objects.get().title, "고친 제목")

    def test_검사에_실패하면_저장하지_않는다(self):
        response = self.client.post(self.edit_url, {**self.data, "title": "가"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors["title"])
        self.assertEqual(Post.objects.get().title, "원래 제목")

    def test_GET은_지우지_않고_댓글_수를_알려_준다(self):
        response = self.client.get(self.delete_url)
        self.assertContains(response, "정말 삭제할까요?")
        self.assertContains(response, "댓글 2개")
        self.assertEqual(Post.objects.count(), 1)

    def test_POST는_지우고_모임_상세로_간다(self):
        response = self.client.post(self.delete_url)
        self.assertRedirects(
            response, reverse("studies:study_detail", args=[self.study.pk])
        )
        self.assertEqual(Post.objects.count(), 0)
        self.assertEqual(Comment.objects.count(), 0)

    def test_상세에_수정_삭제_링크가_있다(self):
        response = self.client.get(self.detail_url)
        self.assertContains(response, self.edit_url)
        self.assertContains(response, self.delete_url)

    def test_없는_글은_404(self):
        for name in ["studies:post_edit", "studies:post_delete"]:
            url = reverse(name, args=[9999])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post(url).status_code, 404)


class CommentCreateTests(TestCase):
    def setUp(self):
        study = Study.objects.create(title="모임", category="x", capacity=5)
        self.post = Post.objects.create(
            study=study, title="글 제목", author_name="민수", content="글 내용"
        )
        self.url = reverse("studies:comment_create", args=[self.post.pk])
        self.detail_url = reverse("studies:post_detail", args=[self.post.pk])
        self.data = {"author_name": "지은", "content": "좋은 글이에요"}

    def test_상세에_빈_댓글_폼이_있다(self):
        response = self.client.get(self.detail_url)
        self.assertFalse(response.context["comment_form"].is_bound)
        self.assertContains(response, f'action="{self.url}"')
        self.assertContains(response, 'rows="3"')

    def test_통과하면_저장하고_상세로_간다(self):
        response = self.client.post(self.url, self.data)
        self.assertRedirects(response, self.detail_url)
        self.assertEqual(Comment.objects.get().post, self.post)

    def test_실패하면_저장하지_않고_상세에_오류를_보여_준다(self):
        response = self.client.post(self.url, {**self.data, "author_name": ""})
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "studies/post_detail.html")
        self.assertTrue(response.context["comment_form"].errors["author_name"])
        self.assertContains(response, "좋은 글이에요")
        self.assertContains(response, "글 내용")
        self.assertEqual(Comment.objects.count(), 0)

    def test_GET은_405(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)

    def test_없는_글은_404(self):
        url = reverse("studies:comment_create", args=[9999])
        self.assertEqual(self.client.post(url, self.data).status_code, 404)
