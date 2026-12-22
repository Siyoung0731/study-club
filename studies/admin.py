from functools import partial

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.forms import modelformset_factory
from django.shortcuts import redirect, render
from django.urls import path, reverse
from django.utils.http import urlencode

from .models import Comment, Post, Study
from .screenshot_import import (
    ALLOWED_MEDIA_TYPES,
    MAX_IMAGE_BYTES,
    ScreenshotError,
    extract_from_screenshot,
    to_admin_initial,
)

# 관리자 페이지 맨 위 제목과 브라우저 탭 제목
admin.site.site_header = "함께 공부해요 관리"
admin.site.site_title = "함께 공부해요 관리"


# 한 번에 올릴 수 있는 스크린샷 수 (한 장씩 Claude에게 보내서 시간이 걸리기 때문)
MAX_IMAGES = 10


class MultipleFileInput(forms.ClearableFileInput):
    """파일을 여러 개 고를 수 있는 입력칸."""

    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """여러 파일을 받는 필드. 결과는 파일들의 리스트다."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        clean_one = super().clean
        if isinstance(data, (list, tuple)):
            return [clean_one(item, initial) for item in data]
        return [clean_one(data, initial)]


class ScreenshotForm(forms.Form):
    images = MultipleFileField(label="스크린샷 이미지")

    def clean_images(self):
        images = self.cleaned_data["images"]
        if len(images) > MAX_IMAGES:
            raise forms.ValidationError(f"한 번에 {MAX_IMAGES}장까지 올릴 수 있어요.")
        for image in images:
            if image.content_type not in ALLOWED_MEDIA_TYPES:
                raise forms.ValidationError(
                    f"{image.name}: PNG, JPG, GIF, WEBP 이미지만 올릴 수 있어요."
                )
            if image.size > MAX_IMAGE_BYTES:
                raise forms.ValidationError(
                    f"{image.name}: 이미지가 너무 커요. 5MB 이하로 올려 주세요."
                )
        return images


def screenshot_import_view(request, model_admin, kind):
    """스크린샷을 받아 Claude로 읽고, 사람이 확인할 수 있는 화면으로 보낸다.

    - 한 장: 값이 채워진 관리자 '추가' 화면으로 보낸다.
    - 여러 장: 읽은 결과를 한 화면에 모아 보여 주고, 확인 후 한꺼번에 저장한다.
    """
    if not model_admin.has_add_permission(request):
        raise PermissionDenied

    # 모아 보기 화면에서 "모두 저장"을 누른 경우 (formset 관리 값이 함께 온다)
    if request.method == "POST" and "form-TOTAL_FORMS" in request.POST:
        return _save_reviewed(request, model_admin)

    opts = model_admin.model._meta
    form = ScreenshotForm(request.POST or None, request.FILES or None)

    if request.method == "POST" and form.is_valid():
        images = form.cleaned_data["images"]
        results, failures = [], []
        for image in images:
            try:
                data = extract_from_screenshot(kind, image.read(), image.content_type)
            except ScreenshotError as error:
                failures.append(f"{image.name}: {error}")
            else:
                results.append(to_admin_initial(kind, data))

        if not results:
            for failure in failures:
                form.add_error(None, failure)
        elif len(images) == 1:
            add_url = reverse(f"admin:{opts.app_label}_{opts.model_name}_add")
            messages.info(request, "스크린샷에서 읽은 값이에요. 내용을 확인하고 저장해 주세요.")
            return redirect(f"{add_url}?{urlencode(results[0])}")
        else:
            formset = _formset_class(model_admin.model, extra=len(results))(
                queryset=model_admin.model.objects.none(), initial=results
            )
            return _render_review(request, model_admin, formset, failures)

    context = {
        **model_admin.admin_site.each_context(request),
        "title": f"스크린샷으로 {opts.verbose_name} 추가",
        "opts": opts,
        "form": form,
        "max_images": MAX_IMAGES,
    }
    return render(request, "admin/studies/screenshot_upload.html", context)


def _formset_class(model, extra):
    """읽은 결과 개수만큼 입력 줄을 가진 폼 묶음. '삭제'를 체크하면 그 줄은 저장하지 않는다."""
    return modelformset_factory(model, fields="__all__", extra=extra, can_delete=True)


def _render_review(request, model_admin, formset, failures=()):
    opts = model_admin.model._meta
    context = {
        **model_admin.admin_site.each_context(request),
        "title": f"스크린샷으로 {opts.verbose_name} 여러 개 추가",
        "opts": opts,
        "formset": formset,
        "failures": failures,
    }
    return render(request, "admin/studies/screenshot_review.html", context)


def _save_reviewed(request, model_admin):
    """모아 보기 화면에서 확인한 값들을 한꺼번에 저장한다."""
    opts = model_admin.model._meta
    formset = _formset_class(model_admin.model, extra=0)(
        request.POST, queryset=model_admin.model.objects.none()
    )
    if not formset.is_valid():
        return _render_review(request, model_admin, formset)

    saved = formset.save()
    for obj in saved:
        model_admin.log_addition(request, obj, [{"added": {}}])
    if saved:
        messages.success(request, f"{opts.verbose_name} {len(saved)}개를 저장했어요.")
    else:
        messages.info(request, "저장한 것이 없어요.")
    return redirect(reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist"))


class ScreenshotImportMixin:
    """목록 화면에 '스크린샷으로 추가' 버튼과 업로드 화면 주소를 붙여 준다.

    사용하는 쪽에서 screenshot_kind를 "study" / "post" / "comment" 중 하나로 정한다.
    """

    screenshot_kind = None
    change_list_template = "admin/studies/screenshot_change_list.html"

    def get_urls(self):
        opts = self.model._meta
        view = self.admin_site.admin_view(
            partial(screenshot_import_view, model_admin=self, kind=self.screenshot_kind)
        )
        custom = path(
            "screenshot/",
            view,
            name=f"{opts.app_label}_{opts.model_name}_screenshot",
        )
        return [custom] + super().get_urls()


@admin.register(Study)
class StudyAdmin(ScreenshotImportMixin, admin.ModelAdmin):
    screenshot_kind = "study"
    list_display = ["title", "category", "members", "capacity", "is_open"]
    list_filter = ["category", "is_open"]
    search_fields = ["title"]


class CommentInline(admin.TabularInline):
    """게시글 수정 화면 아래에 댓글을 표 형태로 보여 준다."""

    model = Comment
    extra = 1  # 새 댓글을 적을 빈 줄 1개
    readonly_fields = ["created_at"]


@admin.register(Post)
class PostAdmin(ScreenshotImportMixin, admin.ModelAdmin):
    screenshot_kind = "post"
    list_display = ["title", "study", "category", "author_name", "created_at"]
    list_filter = ["study", "category"]
    search_fields = ["title"]
    readonly_fields = ["created_at", "updated_at"]
    inlines = [CommentInline]


@admin.register(Comment)
class CommentAdmin(ScreenshotImportMixin, admin.ModelAdmin):
    screenshot_kind = "comment"
    list_display = ["post", "author_name", "created_at"]
