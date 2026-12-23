from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.http import HttpResponseRedirect
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST


# 오류 보고서에 비밀번호가 남지 않게 가린다.
@sensitive_post_parameters("password1", "password2")
def signup(request):
    if request.method == "POST":
        # 아이디 중복, 비밀번호 규칙, 비밀번호 확인 일치는 Django의 폼이 검사한다.
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()  # 비밀번호는 암호화(해시)되어 저장된다.
            login(request, user)  # 가입하자마자 로그인 상태로 만든다.
            return redirect("studies:home")
    else:
        form = UserCreationForm()

    # GET이거나 검사에 실패한 POST가 여기로 온다.
    return render(request, "accounts/signup.html", {"form": form})


def get_login_redirect_url(request, next_url):
    # next는 주소창에서 누구나 바꿀 수 있으므로, 우리 사이트 안의 주소일 때만 따른다.
    # 검사하지 않으면 로그인 직후 가짜 사이트로 보내는 데 악용될 수 있다.
    if url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return reverse("studies:home")


@sensitive_post_parameters("password")
def login_view(request):  # 이름이 login이면 위에서 가져온 login 함수와 겹친다.
    # 처음에는 주소(?next=)에서, 폼을 보낸 뒤에는 숨긴 입력칸에서 읽는다.
    next_url = request.POST.get("next", request.GET.get("next", ""))

    if request.method == "POST":
        # 아이디와 비밀번호가 맞는지는 Django의 폼이 검사한다.
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            # redirect()는 문자열을 뷰 이름으로도 해석하므로 주소 그대로 이동시킨다.
            return HttpResponseRedirect(get_login_redirect_url(request, next_url))
    else:
        form = AuthenticationForm(request)

    return render(request, "accounts/login.html", {"form": form, "next": next_url})


@require_POST  # 링크(GET)만으로는 로그아웃되지 않게 한다.
def logout_view(request):
    logout(request)
    return redirect("studies:home")
