from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters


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
