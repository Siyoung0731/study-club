from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render

from .forms import PostForm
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
    # 이 모임의 게시글을 최신 글부터(작성 시각이 같으면 번호가 큰 글부터) 가져오고,
    # 글마다 댓글 수도 함께 센다. Count 집계는 기본 정렬이 적용되지 않아 order_by를 직접 쓴다.
    posts = study.posts.annotate(comment_count=Count("comments")).order_by(
        "-created_at", "-pk"
    )
    return render(
        request,
        "studies/study_detail.html",
        {"study": study, "posts": posts},
    )


def post_create(request, pk):
    # 글이 속할 모임은 주소의 번호로 정한다. 없는 번호면 404.
    study = get_object_or_404(Study, pk=pk)

    if request.method == "POST":
        form = PostForm(request.POST)
        if form.is_valid():
            # 바로 저장하지 않고, 모임을 채운 다음 저장한다.
            post = form.save(commit=False)
            post.study = study
            post.save()
            return redirect("studies:post_detail", pk=post.pk)
    else:
        form = PostForm()

    # GET이거나 검사에 실패한 POST가 여기로 온다.
    return render(request, "studies/post_form.html", {"study": study, "form": form})


def post_detail(request, pk):
    # 없는 번호로 들어오면 404를 보여 준다.
    post = get_object_or_404(Post.objects.select_related("study"), pk=pk)
    comments = post.comments.all()
    return render(
        request,
        "studies/post_detail.html",
        {"study": post.study, "post": post, "comments": comments},
    )


def post_edit(request, pk):
    # 없는 번호면 404. 누구나 수정할 수 있다(권한은 로그인을 붙일 때 추가).
    post = get_object_or_404(Post.objects.select_related("study"), pk=pk)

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


def post_delete(request, pk):
    post = get_object_or_404(Post.objects.select_related("study"), pk=pk)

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
