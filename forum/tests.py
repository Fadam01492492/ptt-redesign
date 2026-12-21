import json
import tempfile
import uuid

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings

from .models import Board, Category, Comment, Feedback, PageView, Post, Reaction, UserEvent

VID = "11111111-2222-4333-8444-555555555555"


class TrackingApiTests(TestCase):
    def setUp(self):
        # enforce_csrf_checks：模擬真實瀏覽器，確認 CSRF 保護有開而且前端帶得到 token
        self.c = Client(enforce_csrf_checks=True)
        self.c.cookies["ptt_vid"] = VID
        self.c.get("/")  # 取得 csrftoken cookie
        self.token = self.c.cookies["csrftoken"].value

    def post_json(self, url, data):
        return self.c.post(url, json.dumps(data), content_type="application/json", HTTP_X_CSRFTOKEN=self.token)

    def post_beacon(self, data, **headers):
        """sendBeacon 的格式：FormData 的 payload 欄位（不帶 CSRF token）"""
        return self.c.post("/api/track/", {"payload": json.dumps(data)}, **headers)

    def test_csrf_required_for_feedback_apis(self):
        for url in ("/api/reaction/", "/api/feedback/"):
            r = self.c.post(url, json.dumps({"path": "/", "value": "up", "message": "hi"}), content_type="application/json")
            self.assertEqual(r.status_code, 403, url)

    def test_track_same_origin_only(self):
        ok = {"vid": VID, "events": []}
        self.assertEqual(self.post_beacon(ok, HTTP_ORIGIN="http://testserver").status_code, 200)
        self.assertEqual(self.post_beacon(ok, HTTP_ORIGIN="https://evil.example").status_code, 403)
        self.assertEqual(self.post_beacon(ok, HTTP_SEC_FETCH_SITE="cross-site").status_code, 403)

    def test_page_view_dwell_and_events(self):
        pv = str(uuid.uuid4())
        r = self.post_beacon({"vid": VID, "sid": "s1", "events": [
            {"type": "page_view", "pv": pv, "path": "/bbs/Tech_Job/", "ref": "", "w": 1280},
        ]})
        self.assertEqual(r.json()["saved"], 1)
        view = PageView.objects.get(id=pv)
        self.assertEqual(view.page_type, "board")
        self.assertEqual(view.visitor_id, VID)

        # 停留時間只會往上更新（亂序或重送不會變小）
        self.post_beacon({"vid": VID, "events": [{"type": "page_dwell", "pv": pv, "path": "/bbs/Tech_Job/", "ms": 8000}]})
        self.post_beacon({"vid": VID, "events": [{"type": "page_dwell", "pv": pv, "path": "/bbs/Tech_Job/", "ms": 3000}]})
        view.refresh_from_db()
        self.assertEqual(view.dwell_ms, 8000)

        r = self.c.post("/api/track/", content_type="application/json", data={"vid": VID, "sid": "s1", "events": [
            {"type": "board_search", "pv": pv, "path": "/bbs/Tech_Job/", "target": "Tech_Job", "detail": {"q": "面試"}},
            {"type": "hacker_event", "pv": pv, "path": "/"},  # 不在白名單
            {"type": "feedback_vote", "pv": pv, "path": "/"},  # 只能由回饋 API 寫入
        ]}, HTTP_ORIGIN="http://testserver")
        self.assertEqual(r.json(), {"ok": True, "saved": 1, "skipped": 2})
        ev = UserEvent.objects.get()
        self.assertEqual((ev.event_type, ev.page_type, ev.detail), ("board_search", "board", {"q": "面試"}))
        self.assertEqual(str(ev.page_view_id), pv)

    def test_dwell_creates_missing_page_view(self):
        pv = str(uuid.uuid4())
        self.post_beacon({"vid": VID, "events": [{"type": "page_dwell", "pv": pv, "path": "/post/3/", "ms": 4200}]})
        self.assertEqual(PageView.objects.get(id=pv).dwell_ms, 4200)

    def test_bad_payload(self):
        self.assertEqual(self.post_beacon({"events": "nope"}).status_code, 400)

    def test_reaction_vote_change_cancel(self):
        r = self.post_json("/api/reaction/", {"path": "/", "value": "up"})
        self.assertEqual(r.json()["up"], 1)
        self.assertEqual(r.json()["mine"], "up")
        r = self.post_json("/api/reaction/", {"path": "/", "value": "down"})
        self.assertEqual((r.json()["up"], r.json()["down"], r.json()["mine"]), (0, 1, "down"))
        r = self.post_json("/api/reaction/", {"path": "/", "value": "down"})
        self.assertEqual((r.json()["down"], r.json()["mine"]), (0, ""))
        self.assertEqual(Reaction.objects.count(), 0)
        self.assertEqual(UserEvent.objects.filter(event_type="feedback_vote").count(), 3)

    def test_vote_shows_on_page(self):
        self.post_json("/api/reaction/", {"path": "/boards/", "value": "up"})
        html = self.c.get("/boards/").content.decode()
        self.assertIn('data-vote="up" aria-pressed="true"', html)

    def test_feedback_json_and_form(self):
        r = self.post_json("/api/feedback/", {"path": "/search/", "category": "ui", "rating": "4", "message": "篩選很好用"})
        self.assertTrue(r.json()["ok"])
        fb = Feedback.objects.get()
        self.assertEqual((fb.category, fb.rating, fb.page_type), ("ui", 4, "search"))
        self.assertEqual(self.post_json("/api/feedback/", {"message": "x"}).status_code, 400)
        # 沒有 JS 時的一般表單送出：導回原頁
        r = self.c.post("/api/feedback/", {"csrfmiddlewaretoken": self.token, "path": "/boards/", "message": "不錯"})
        self.assertRedirects(r, "/boards/", fetch_redirect_response=False)
        self.assertEqual(Feedback.objects.count(), 2)

    def test_pages_include_tracker_and_feedback(self):
        html = self.c.get("/").content.decode()
        for snippet in ('name="csrf-token"', "js/track.", "data-reaction", "feedbackDialog", 'data-track="search_hero"'):
            self.assertIn(snippet, html)


class StatsTests(TestCase):
    def test_staff_only_and_renders(self):
        self.assertEqual(self.client.get("/stats/").status_code, 302)
        User.objects.create_superuser("boss", "b@example.com", "pw-123456")
        self.client.login(username="boss", password="pw-123456")
        pv = uuid.uuid4()
        PageView.objects.create(id=pv, visitor_id=VID, path="/", page_type="home", dwell_ms=12000)
        UserEvent.objects.create(event_type="search_hero", visitor_id=VID, path="/", page_type="home",
                                 detail={"q": "面試"})
        Reaction.objects.create(visitor_id=VID, path="/", page_type="home", value="up")
        Feedback.objects.create(category="bug", message="手機版按鈕太小", rating=3)
        r = self.client.get("/stats/?days=7")
        self.assertEqual(r.status_code, 200)
        html = r.content.decode()
        for snippet in ("首頁搜尋框", "12.0", "手機版按鈕太小", "q=面試", 'data-track="off"'):
            self.assertIn(snippet, html)
        csv_resp = self.client.get("/stats/export/events.csv")
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("search_hero", csv_resp.content.decode("utf-8-sig"))
        self.assertEqual(self.client.get("/stats/export/nope.csv").status_code, 404)


class ImageUploadTests(TestCase):
    FAKE_JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 16
    FAKE_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16

    def setUp(self):
        self.user = User.objects.create_user("tester", "t@example.com", "pw-123456")
        self.client.login(username="tester", password="pw-123456")
        cat = Category.objects.create(name="科技", slug="tech")
        self.board = Board.objects.create(name="Tech_Job", zh_name="科技工作", category=cat)

    def test_post_and_comment_image_upload(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with override_settings(MEDIA_ROOT=tmpdir):
                jpg = SimpleUploadedFile("photo.jpg", self.FAKE_JPG, content_type="image/jpeg")
                r = self.client.post("/post/new/", {
                    "board": self.board.pk, "prefix": "分享", "title": "附圖測試", "content": "測試內文", "image": jpg,
                })
                self.assertEqual(r.status_code, 302)
                post = Post.objects.get(title="附圖測試")
                self.assertTrue(post.image.name.endswith(".jpg"))

                # 推文僅附圖不填文字也可送出
                png = SimpleUploadedFile("reply.png", self.FAKE_PNG, content_type="image/png")
                r = self.client.post(post.get_absolute_url(), {"kind": "push", "content": "", "image": png})
                self.assertEqual(r.status_code, 302)
                comment = Comment.objects.get(post=post)
                self.assertTrue(comment.image.name.endswith(".png"))

                # 推文內容與附圖皆空會被擋下
                r = self.client.post(post.get_absolute_url(), {"kind": "push", "content": "   "})
                self.assertEqual(r.status_code, 200)
                self.assertEqual(Comment.objects.filter(post=post).count(), 1)

    def test_reject_invalid_image_format(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with override_settings(MEDIA_ROOT=tmpdir):
                bad_ext = SimpleUploadedFile("anim.gif", b"GIF89a", content_type="image/gif")
                r = self.client.post("/post/new/", {
                    "board": self.board.pk, "prefix": "討論", "title": "不支援格式", "content": "測試", "image": bad_ext,
                })
                self.assertEqual(r.status_code, 200)
                self.assertFalse(Post.objects.filter(title="不支援格式").exists())

                spoofed = SimpleUploadedFile("fake.jpg", b"not-a-real-jpg", content_type="image/jpeg")
                r = self.client.post("/post/new/", {
                    "board": self.board.pk, "prefix": "討論", "title": "假JPG", "content": "測試", "image": spoofed,
                })
                self.assertEqual(r.status_code, 200)
                self.assertFalse(Post.objects.filter(title="假JPG").exists())


class PostEditTests(TestCase):
    FAKE_JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 16
    FAKE_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16

    def setUp(self):
        self.author = User.objects.create_user("author", "a@example.com", "pw-123456")
        self.other = User.objects.create_user("other", "o@example.com", "pw-123456")
        cat = Category.objects.create(name="科技", slug="tech-edit")
        self.board = Board.objects.create(name="Soft_Job", zh_name="軟體工作", category=cat)
        self.post = Post.objects.create(board=self.board, author=self.author, title="原標題", content="原內文")

    def test_edit_permission_and_update(self):
        edit_url = f"/post/{self.post.pk}/edit/"
        # 未登入導向登入頁
        self.assertEqual(self.client.get(edit_url).status_code, 302)

        # 非作者回傳 403
        self.client.login(username="other", password="pw-123456")
        self.assertEqual(self.client.get(edit_url).status_code, 403)
        self.assertEqual(self.client.post(edit_url, {"title": "竄改", "content": "竄改"}).status_code, 403)

        # 作者可編輯標題、內文與封面圖片，也可清除已上傳圖片
        self.client.login(username="author", password="pw-123456")
        with tempfile.TemporaryDirectory() as tmpdir:
            with override_settings(MEDIA_ROOT=tmpdir):
                jpg = SimpleUploadedFile("cover.jpg", self.FAKE_JPG, content_type="image/jpeg")
                r = self.client.post(edit_url, {
                    "title": "新標題", "content": "新內文", "image": jpg, "image_url": "",
                })
                self.assertRedirects(r, self.post.get_absolute_url(), fetch_redirect_response=False)
                self.post.refresh_from_db()
                self.assertEqual((self.post.title, self.post.content), ("新標題", "新內文"))
                self.assertTrue(self.post.image.name.endswith(".jpg"))

                # 清除圖片並改填外部網址
                r = self.client.post(edit_url, {
                    "title": "新標題2", "content": "新內文2", "clear_image": "1", "image_url": "https://example.com/a.png",
                })
                self.assertRedirects(r, self.post.get_absolute_url(), fetch_redirect_response=False)
                self.post.refresh_from_db()
                self.assertFalse(bool(self.post.image))
                self.assertEqual(self.post.image_url, "https://example.com/a.png")
