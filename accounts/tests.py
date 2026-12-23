from django.contrib.auth.models import User
from django.test import RequestFactory, TestCase
from django.urls import reverse

from .views import get_login_redirect_url

# 테스트용 계정은 만들지 않는다(CLAUDE.md). 가입·로그인 성공은 브라우저에서 직접 확인한다.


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


class LoginTests(TestCase):
    def test_GET은_빈_로그인_폼을_보여_준다(self):
        response = self.client.get(reverse("accounts:login"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/login.html")
        self.assertFalse(response.context["form"].is_bound)

    def test_next는_폼의_숨긴_칸에_담긴다(self):
        response = self.client.get(reverse("accounts:login"), {"next": "/studies/"})
        self.assertContains(response, 'name="next" value="/studies/"')

    def test_없는_계정으로는_로그인되지_않고_next를_유지한다(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "nobody", "password": "wrong", "next": "/studies/"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].non_field_errors())
        self.assertEqual(response.context["next"], "/studies/")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_로그인하지_않으면_메뉴에_로그인_링크가_있다(self):
        response = self.client.get(reverse("studies:home"))
        self.assertContains(response, reverse("accounts:login"))


class LoginRedirectTests(TestCase):
    def redirect_url(self, next_url):
        request = RequestFactory().get(reverse("accounts:login"))
        return get_login_redirect_url(request, next_url)

    def test_우리_사이트_안의_next는_그대로_따른다(self):
        self.assertEqual(self.redirect_url("/studies/1/"), "/studies/1/")

    def test_next가_없으면_홈으로_간다(self):
        self.assertEqual(self.redirect_url(""), reverse("studies:home"))

    def test_다른_사이트_주소는_무시하고_홈으로_간다(self):
        for next_url in ["https://evil.example/", "//evil.example/", "javascript:alert(1)"]:
            with self.subTest(next_url=next_url):
                self.assertEqual(self.redirect_url(next_url), reverse("studies:home"))


class LogoutTests(TestCase):
    def test_POST로_로그아웃하면_홈으로_간다(self):
        response = self.client.post(reverse("accounts:logout"))
        self.assertRedirects(response, reverse("studies:home"))

    def test_GET은_받지_않는다(self):
        response = self.client.get(reverse("accounts:logout"))
        self.assertEqual(response.status_code, 405)
