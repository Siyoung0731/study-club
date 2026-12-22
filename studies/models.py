from django.db import models


class Study(models.Model):
    title = models.CharField("모임 이름", max_length=100)
    category = models.CharField("분야", max_length=50)
    schedule = models.CharField("일정", max_length=100)
    place = models.CharField("장소", max_length=100)
    members = models.PositiveIntegerField("현재 인원", default=0)
    capacity = models.PositiveIntegerField("정원")
    is_open = models.BooleanField("모집 중", default=True)
    description = models.TextField("소개", blank=True)
    created_at = models.DateTimeField("만든 시각", auto_now_add=True)

    class Meta:
        verbose_name = "모임"
        verbose_name_plural = "모임"

    def __str__(self):
        return self.title


class Post(models.Model):
    class Category(models.TextChoices):
        NOTICE = "notice", "공지"
        QUESTION = "question", "질문"
        FREE = "free", "자유"

    study = models.ForeignKey(
        Study,
        on_delete=models.CASCADE,
        related_name="posts",
        verbose_name="모임",
    )
    category = models.CharField(
        "분류",
        max_length=10,
        choices=Category.choices,
        default=Category.FREE,
    )
    title = models.CharField("제목", max_length=200)
    author_name = models.CharField("작성자", max_length=50)
    content = models.TextField("내용")
    is_pinned = models.BooleanField("상단 고정", default=False)
    created_at = models.DateTimeField("작성 시각", auto_now_add=True)
    updated_at = models.DateTimeField("수정 시각", auto_now=True)

    class Meta:
        # 고정된 글이 먼저, 그다음 최신 글 순서
        ordering = ["-is_pinned", "-created_at"]
        verbose_name = "게시글"
        verbose_name_plural = "게시글"

    def __str__(self):
        return f"[{self.get_category_display()}] {self.title}"


class Comment(models.Model):
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="comments",
        verbose_name="게시글",
    )
    author_name = models.CharField("작성자", max_length=50)
    content = models.TextField("내용")
    created_at = models.DateTimeField("작성 시각", auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "댓글"
        verbose_name_plural = "댓글"

    def __str__(self):
        return f"{self.author_name}: {self.content[:20]}"
