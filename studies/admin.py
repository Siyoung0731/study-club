from functools import partial

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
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


class ScreenshotForm(forms.Form):
    image = forms.FileField(label="스크린샷 이미지")

    def clean_image(self):
        image = self.cleaned_data["image"]
        if image.content_type not in ALLOWED_MEDIA_TYPES:
            raise forms.ValidationError("PNG, JPG, GIF, WEBP 이미지만 올릴 수 있어요.")
        if image.size > MAX_IMAGE_BYTES:
            raise forms.ValidationError("이미지가 너무 커요. 5MB 이하로 올려 주세요.")
        return image


def screenshot_import_view(request, model_admin, kind):
    """스크린샷을 받아 Claude로 읽고, 값이 채워진 관리자 '추가' 화면으로 보낸다."""
    if not model_admin.has_add_permission(request):
        raise PermissionDenied

    opts = model_admin.model._meta
    form = ScreenshotForm(request.POST or None, request.FILES or None)

    if request.method == "POST" and form.is_valid():
        image = form.cleaned_data["image"]
        try:
            data = extract_from_screenshot(kind, image.read(), image.content_type)
        except ScreenshotError as error:
            form.add_error(None, str(error))
        else:
            add_url = reverse(f"admin:{opts.app_label}_{opts.model_name}_add")
            query = urlencode(to_admin_initial(kind, data))
            messages.info(request, "스크린샷에서 읽은 값이에요. 내용을 확인하고 저장해 주세요.")
            return redirect(f"{add_url}?{query}")

    context = {
        **model_admin.admin_site.each_context(request),
        "title": f"스크린샷으로 {opts.verbose_name} 추가",
        "opts": opts,
        "form": form,
    }
    return render(request, "admin/studies/screenshot_upload.html", context)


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
