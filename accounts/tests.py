from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

# 테스트용 계정은 만들지 않는다(CLAUDE.md). 가입 성공은 브라우저에서 직접 확인한다.


class SignupTests(TestCase):
    def test_GET은_빈_가입_폼을_보여_준다(self):
        response = self.client.get(reverse("accounts:signup"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/signup.html")
        self.assertFalse(response.context["form"].is_bound)

    def test_빈_칸으로_보내면_가입되지_않고_오류를_보여_준다(self):
        response = self.client.post(reverse("accounts:signup"), {})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(User.objects.count(), 0)

    def test_로그인하지_않으면_메뉴에_회원가입_링크가_있다(self):
        response = self.client.get(reverse("studies:home"))
        self.assertContains(response, reverse("accounts:signup"))
