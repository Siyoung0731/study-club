import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import Post, Study
from .screenshot_import import (
    ScreenshotError,
    extract_from_screenshot,
    to_admin_initial,
)

# 1x1 크기의 아주 작은 PNG 이미지
TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06"
    b"\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe"
    b"\x02\xfe\xa7\x1c\x9a\x8f\x00\x00\x00\x00IEND\xaeB`\x82"
)


class ToAdminInitialTests(TestCase):
    def test_study_values_and_closed_checkbox(self):
        initial = to_admin_initial(
            "study",
            {
                "title": "파이썬 첫걸음",
                "category": "프로그래밍",
                "schedule": "",
                "place": "온라인",
                "members": 5,
                "capacity": 8,
                "is_open": False,
                "description": "",
            },
        )
        self.assertEqual(initial["title"], "파이썬 첫걸음")
        self.assertEqual(initial["capacity"], 8)
        self.assertNotIn("schedule", initial)  # 빈 값은 넣지 않는다
        self.assertEqual(initial["is_open"], "")  # 마감 → 체크 해제

    def test_post_finds_study_by_title(self):
        study = Study.objects.create(title="파이썬 첫걸음", category="a", schedule="b", place="c", capacity=5)
        initial = to_admin_initial(
            "post",
            {"study_title": "파이썬 첫걸음", "category": "question", "title": "질문", "author_name": "민수", "content": "내용"},
        )
        self.assertEqual(initial["study"], study.pk)

    def test_post_unknown_study_left_empty(self):
        initial = to_admin_initial(
            "post",
            {"study_title": "없는 모임", "category": "", "title": "t", "author_name": "a", "content": "c"},
        )
        self.assertNotIn("study", initial)
        self.assertNotIn("category", initial)

    def test_comment_finds_post_by_partial_title(self):
        study = Study.objects.create(title="s", category="a", schedule="b", place="c", capacity=5)
        post = Post.objects.create(study=study, title="첫 모임 공지드립니다", author_name="a", content="c")
        initial = to_admin_initial(
            "comment", {"post_title": "첫 모임 공지", "author_name": "지수", "content": "감사합니다"}
        )
        self.assertEqual(initial["post"], post.pk)


class ExtractFromScreenshotTests(TestCase):
    def _fake_client(self, payload, stop_reason="end_turn"):
        response = SimpleNamespace(
            stop_reason=stop_reason,
            content=[SimpleNamespace(type="text", text=json.dumps(payload))],
        )
        client = MagicMock()
        client.beta.messages.create.return_value = response
        return client

    def test_sends_image_and_parses_json(self):
        payload = {"author_name": "지수", "content": "좋아요", "post_title": ""}
        client = self._fake_client(payload)
        with patch("studies.screenshot_import.anthropic.Anthropic", return_value=client):
            result = extract_from_screenshot("comment", TINY_PNG, "image/png")
        self.assertEqual(result, payload)

        kwargs = client.beta.messages.create.call_args.kwargs
        image_block = kwargs["messages"][0]["content"][0]
        self.assertEqual(image_block["type"], "image")
        self.assertEqual(image_block["source"]["media_type"], "image/png")
        self.assertEqual(kwargs["output_config"]["format"]["type"], "json_schema")

    def test_rejects_non_image_type(self):
        with self.assertRaises(ScreenshotError):
            extract_from_screenshot("study", b"abc", "application/pdf")

    def test_refusal_becomes_friendly_error(self):
        client = self._fake_client({}, stop_reason="refusal")
        with patch("studies.screenshot_import.anthropic.Anthropic", return_value=client):
            with self.assertRaises(ScreenshotError):
                extract_from_screenshot("study", TINY_PNG, "image/png")


class AdminScreenshotViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser("admin", "a@example.com", "pw")

    def setUp(self):
        self.client.force_login(self.admin)

    def test_changelist_shows_button(self):
        response = self.client.get(reverse("admin:studies_study_changelist"))
        self.assertContains(response, reverse("admin:studies_study_screenshot"))

    def test_upload_page_opens(self):
        for model in ("study", "post", "comment"):
            response = self.client.get(reverse(f"admin:studies_{model}_screenshot"))
            self.assertEqual(response.status_code, 200)

    def test_upload_redirects_to_prefilled_add_form(self):
        extracted = {
            "title": "출근 전 영어 회화",
            "category": "외국어",
            "schedule": "매주 월·수·금 아침 7시",
            "place": "온라인",
            "members": 3,
            "capacity": 6,
            "is_open": True,
            "description": "",
        }
        upload = SimpleUploadedFile("shot.png", TINY_PNG, content_type="image/png")
        with patch("studies.admin.extract_from_screenshot", return_value=extracted):
            response = self.client.post(reverse("admin:studies_study_screenshot"), {"image": upload}, follow=True)

        # 추가 화면으로 이동했고, 입력칸에 값이 채워져 있어야 한다.
        self.assertEqual(response.redirect_chain[-1][0].split("?")[0], reverse("admin:studies_study_add"))
        self.assertContains(response, 'value="출근 전 영어 회화"')
        self.assertContains(response, 'value="6"')
        self.assertContains(response, "스크린샷에서 읽은 값이에요")
        self.assertEqual(Study.objects.count(), 0)  # 아직 저장되지 않았다

    def test_closed_study_checkbox_is_unchecked(self):
        extracted = {"title": "독서", "category": "독서", "schedule": "", "place": "", "members": 10,
                     "capacity": 10, "is_open": False, "description": ""}
        upload = SimpleUploadedFile("shot.png", TINY_PNG, content_type="image/png")
        with patch("studies.admin.extract_from_screenshot", return_value=extracted):
            response = self.client.post(reverse("admin:studies_study_screenshot"), {"image": upload}, follow=True)
        self.assertNotContains(response, 'name="is_open" checked')

    def test_error_message_is_shown_on_upload_page(self):
        upload = SimpleUploadedFile("shot.png", TINY_PNG, content_type="image/png")
        with patch("studies.admin.extract_from_screenshot", side_effect=ScreenshotError("API 키가 설정되지 않았어요.")):
            response = self.client.post(reverse("admin:studies_study_screenshot"), {"image": upload})
        self.assertContains(response, "API 키가 설정되지 않았어요.")

    def test_non_image_file_is_rejected(self):
        upload = SimpleUploadedFile("a.txt", b"hello", content_type="text/plain")
        response = self.client.post(reverse("admin:studies_study_screenshot"), {"image": upload})
        self.assertContains(response, "PNG, JPG, GIF, WEBP")

    def test_anonymous_user_is_redirected_to_login(self):
        self.client.logout()
        response = self.client.get(reverse("admin:studies_study_screenshot"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)
