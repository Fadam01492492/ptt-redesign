# Generated for Homework 3: local JPG/PNG image upload for Post and Comment

from django.db import migrations, models
import forum.models


class Migration(migrations.Migration):

    dependencies = [
        ("forum", "0002_user_feedback_tracking"),
    ]

    operations = [
        migrations.AddField(
            model_name="comment",
            name="image",
            field=models.FileField(
                blank=True,
                null=True,
                upload_to="comments/%Y/%m/",
                validators=[forum.models.validate_jpg_png_image],
                verbose_name="附圖（JPG／PNG）",
            ),
        ),
        migrations.AlterField(
            model_name="comment",
            name="content",
            field=models.CharField(blank=True, max_length=100, verbose_name="推文內容"),
        ),
        migrations.AddField(
            model_name="post",
            name="image",
            field=models.FileField(
                blank=True,
                help_text="支援本機上傳 .jpg / .jpeg / .png（上限 5 MB）",
                null=True,
                upload_to="posts/%Y/%m/",
                validators=[forum.models.validate_jpg_png_image],
                verbose_name="上傳圖片（JPG／PNG）",
            ),
        ),
    ]
