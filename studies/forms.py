from django import forms

from .models import Comment, Post


class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        # 모임(study)은 사용자가 고르지 않는다. 주소의 번호로 뷰에서 정한다.
        fields = ["category", "title", "author_name", "content"]

    def clean_title(self):
        title = self.cleaned_data["title"]
        # 띄어쓰기 등 모든 공백을 뺀 글자 수를 센다.
        if len("".join(title.split())) < 2:
            raise forms.ValidationError("제목은 공백을 빼고 두 글자 이상 입력해 주세요.")
        return title


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        # 게시글(post)은 사용자가 고르지 않는다. 주소의 번호로 뷰에서 정한다.
        fields = ["author_name", "content"]
        widgets = {"content": forms.Textarea(attrs={"rows": 3})}
