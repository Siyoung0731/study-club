from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.views.decorators.vary import vary_on_headers

from .forms import CommentForm, PostForm
from .models import Post, Study


def home(request):
    open_count = Study.objects.filter(is_open=True).count()
    return render(request, "studies/home.html", {"open_count": open_count})


def about(request):
    return render(request, "studies/about.html")


def study_list(request):
    # 모임마다 게시글 수를 세고, 번호순으로 정렬한다.
    # Count로 집계하면 모델의 기본 정렬이 적용되지 않으므로 order_by를 직접 붙인다.
    studies = Study.objects.annotate(post_count=Count("posts")).order_by("pk")
    return render(request, "studies/study_list.html", {"studies": studies})


def study_detail(request, pk):
    # 없는 번호로 들어오면 404(페이지를 찾을 수 없음)를 보여 준다.
    study = get_object_or_404(Study, pk=pk)
    # 이 모임의 게시글을 고정 글 먼저, 그다음 최신 글부터(작성 시각이 같으면 번호가 큰 글부터)
    # 가져오고, 글마다 댓글 수도 함께 센다.
    # Count 집계는 기본 정렬이 적용되지 않아 order_by를 직접 쓴다.
    posts = study.posts.annotate(comment_count=Count("comments")).order_by(
        "-is_pinned", "-created_at", "-pk"
    )
    return render(
        request,
        "studies/study_detail.html",
        {"study": study, "posts": posts},
    )


def check_author(request, post):
    # 작성자가 아니면 403. 작성자가 빈 글(author_id가 None)도 여기에 걸린다.
    # 로그인한 회원만 오도록 @login_required와 함께 써야 한다.
    if post.author_id != request.user.pk:
        raise PermissionDenied


@login_required
def post_create(request, pk):
    # 글이 속할 모임은 주소의 번호로 정한다. 없는 번호면 404.
    study = get_object_or_404(Study, pk=pk)

    if request.method == "POST":
        form = PostForm(request.POST)
        if form.is_valid():
            # 바로 저장하지 않고, 모임과 작성자를 채운 다음 저장한다.
            post = form.save(commit=False)
            post.study = study
            post.author = request.user
            post.author_name = request.user.get_username()
            post.save()
            return redirect("studies:post_detail", pk=post.pk)
    else:
        form = PostForm()

    # GET이거나 검사에 실패한 POST가 여기로 온다.
    return render(request, "studies/post_form.html", {"study": study, "form": form})


def post_detail(request, pk):
    # 없는 번호로 들어오면 404를 보여 준다.
    post = get_object_or_404(Post.objects.select_related("study"), pk=pk)
    return render_post_detail(request, post, CommentForm())


def render_post_detail(request, post, comment_form):
    # 글 상세 화면은 post_detail과 comment_create(검사 실패)가 함께 쓴다.
    return render(
        request,
        "studies/post_detail.html",
        {
            "study": post.study,
            "post": post,
            "comments": post.comments.all(),
            "comment_form": comment_form,
        },
    )


def is_htmx(request):
    return request.headers.get("HX-Request") == "true"


def require_login_response(request, next_url):
    """로그인하지 않은 요청을 로그인 화면으로 보내는 응답을 만든다.

    로그인한 뒤에는 next_url로 돌아온다. POST만 받는 주소는 돌아올 수 없으므로,
    요청받은 주소가 아니라 화면이 있는 주소(글 상세 등)를 넘긴다.
    """
    response = redirect_to_login(next_url)
    if not is_htmx(request):
        return response
    # HTMX는 302를 따라가 로그인 화면을 조각 자리에 끼워 넣는다.
    # 그래서 200과 HX-Redirect 헤더를 보내 화면 전체를 이동시킨다.
    return HttpResponse(headers={"HX-Redirect": response.url})


@require_POST  # POST가 아니면 405(허용하지 않는 방식)를 돌려준다.
@vary_on_headers("HX-Request")  # HX-Request에 따라 응답이 달라진다고 캐시에 알린다.
def comment_create(request, pk):
    # @login_required는 HTMX 요청에도 302를 돌려주므로 직접 검사한다.
    if not request.user.is_authenticated:
        return require_login_response(
            request, reverse("studies:post_detail", args=[pk])
        )

    # 댓글이 달릴 글은 주소의 번호로 정한다. 없는 번호면 404.
    post = get_object_or_404(Post.objects.select_related("study"), pk=pk)

    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author_name = request.user.get_username()
        comment.save()
        if is_htmx(request):
            return render(
                request, "studies/partials/_comment.html", {"comment": comment}
            )
        return redirect("studies:post_detail", pk=post.pk)

    if is_htmx(request):
        # 오류가 담긴 폼만 돌려주고, 댓글 목록이 아니라 폼 자리를 바꾸게 한다.
        response = render(
            request,
            "studies/partials/_comment_form.html",
            {"post": post, "comment_form": form},
        )
        response["HX-Retarget"] = "#comment-form"
        response["HX-Reswap"] = "outerHTML"
        return response

    # 검사에 실패하면 입력값과 오류가 담긴 폼으로 상세 화면을 다시 보여 준다.
    return render_post_detail(request, post, form)


@login_required
def post_edit(request, pk):
    # 없는 번호면 404.
    post = get_object_or_404(Post.objects.select_related("study"), pk=pk)
    check_author(request, post)

    if request.method == "POST":
        # instance를 넘기면 새 글을 만들지 않고 이 글을 고친다.
        form = PostForm(request.POST, instance=post)
        if form.is_valid():
            form.save()
            return redirect("studies:post_detail", pk=post.pk)
    else:
        # 기존 값이 채워진 폼을 만든다.
        form = PostForm(instance=post)

    return render(
        request, "studies/post_form.html", {"study": post.study, "form": form}
    )


@login_required
def post_delete(request, pk):
    post = get_object_or_404(Post.objects.select_related("study"), pk=pk)
    # 확인 화면(GET)과 실제 삭제(POST)를 모두 막도록 갈라지기 전에 검사한다.
    check_author(request, post)

    # 확인 화면의 삭제 버튼(POST)을 눌렀을 때만 지운다.
    if request.method == "POST":
        study_pk = post.study.pk
        post.delete()  # 댓글도 함께 지워진다(CASCADE).
        return redirect("studies:study_detail", pk=study_pk)

    return render(
        request,
        "studies/post_confirm_delete.html",
        {"post": post, "comment_count": post.comments.count()},
    )
