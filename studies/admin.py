from django.contrib import admin

from .models import Comment, Post, Study

# 관리자 페이지 맨 위 제목과 브라우저 탭 제목
admin.site.site_header = "함께 공부해요 관리"
admin.site.site_title = "함께 공부해요 관리"


@admin.register(Study)
class StudyAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "members", "capacity", "is_open"]
    list_filter = ["category", "is_open"]
    search_fields = ["title"]


class CommentInline(admin.TabularInline):
    """게시글 수정 화면 아래에 댓글을 표 형태로 보여 준다."""

    model = Comment
    extra = 1  # 새 댓글을 적을 빈 줄 1개
    readonly_fields = ["created_at"]


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = [
        "title",
        "study",
        "category",
        "author_name",
        "is_pinned",
        "created_at",
    ]
    list_editable = ["is_pinned"]  # 목록에서 바로 고정을 켜고 끈다
    list_filter = ["study", "category"]
    search_fields = ["title"]
    readonly_fields = ["created_at", "updated_at"]
    inlines = [CommentInline]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["post", "author_name", "created_at"]
