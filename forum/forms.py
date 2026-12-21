from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from .models import Board, Comment, Post


class SignUpForm(UserCreationForm):
    email = forms.EmailField(label="Email", required=False)

    class Meta:
        model = User
        fields = ("username", "email")
        labels = {"username": "帳號"}
        help_texts = {"username": "英文、數字或 @/./+/-/_，150 字以內"}


class PostForm(forms.ModelForm):
    board = forms.ModelChoiceField(queryset=Board.objects.filter(is_active=True), label="看板")

    class Meta:
        model = Post
        fields = ("board", "prefix", "title", "content", "image", "image_url")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "請輸入標題"}),
            "content": forms.Textarea(attrs={"rows": 10, "placeholder": "內文…貼上圖片網址（.jpg/.png）或 YouTube 連結會自動顯示預覽"}),
            "image": forms.FileInput(attrs={"accept": ".jpg,.jpeg,.png,image/jpeg,image/png"}),
            "image_url": forms.URLInput(attrs={"placeholder": "https://…（貼上圖片網址，或從右側選擇／拖曳本機檔案）"}),
        }


class PostEditForm(PostForm):
    class Meta(PostForm.Meta):
        fields = ("title", "content", "image", "image_url")


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ("kind", "content", "image")
        labels = {"kind": "", "content": "", "image": "附圖"}
        widgets = {
            "kind": forms.Select(attrs={"class": "kind-select"}),
            "content": forms.TextInput(attrs={"placeholder": "我要推文…（最多 100 字，或附加 JPG／PNG 圖片）", "maxlength": 100}),
            "image": forms.ClearableFileInput(attrs={"accept": ".jpg,.jpeg,.png,image/jpeg,image/png", "class": "comment-file-input"}),
        }

    def clean(self):
        cleaned = super().clean()
        content = (cleaned.get("content") or "").strip()
        cleaned["content"] = content
        if not content and not cleaned.get("image") and not self.errors.get("image"):
            raise forms.ValidationError("請輸入推文內容或選擇一張 JPG／PNG 圖片。")
        return cleaned
