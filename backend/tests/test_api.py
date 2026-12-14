from __future__ import annotations

import asyncio
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import SHANGHAI_TZ, Settings, utc_now
from app.mailer import MailDeliveryError, Mailer
from app.main import create_app
from app.matching import MatchingError, generate_derangement
from app.scheduler import dispatch_pending_reveal_emails
from app.security import reset_rate_limits


class RecordingMailer(Mailer):
    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.sent: list[dict] = []
        self.fail_next: bool = False

    async def send_email(
        self,
        to_email: str,
        subject: str,
        text_body: str,
        html_body: str,
    ) -> None:
        if self.fail_next:
            self.fail_next = False
            raise MailDeliveryError("Simulated mail outage")
        self.sent.append(
            {
                "to": to_email,
                "subject": subject,
                "text": text_body,
                "html": html_body,
            }
        )

    def last_otp_for(self, email: str) -> str:
        for item in reversed(self.sent):
            if item["to"] == email and "验证码" in item["subject"]:
                return item["subject"].split("：")[-1].strip()
        raise AssertionError(f"No OTP sent to {email}")


@pytest.fixture()
def env(tmp_path):
    reset_rate_limits()
    now = utc_now().astimezone(SHANGHAI_TZ)
    settings = Settings(
        secret_key="unit-test-secret-key",
        admin_password="super-secret-password",
        database_path=str(tmp_path / "test.db"),
        upload_dir=str(tmp_path / "uploads"),
        frontend_url="https://example.github.io/nkisc-christmas/",
        cors_origins="https://example.github.io/nkisc-christmas/",
        default_submission_deadline=(now + timedelta(days=2)).isoformat(),
        default_reveal_time=(now + timedelta(days=4)).isoformat(),
        default_event_location="公能楼 A203",
        otp_ttl_seconds=600,
        otp_cooldown_seconds=60,
        otp_max_attempts=5,
        mail_backend="console",
        reveal_check_interval_seconds=0,
    )
    mailer = RecordingMailer(settings)
    app = create_app(settings=settings, mailer=mailer)
    with TestClient(app) as client:
        yield client, settings, mailer


def _admin_headers(client: TestClient, password: str = "super-secret-password") -> dict[str, str]:
    resp = client.post("/api/admin/login", json={"password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def _submit_user(
    client: TestClient,
    mailer: RecordingMailer,
    email: str,
    nickname: str,
    short_desc: str,
    detailed_desc: str,
):
    otp_resp = client.post("/api/public/otp/send", json={"email": email, "purpose": "submit"})
    assert otp_resp.status_code == 200, otp_resp.text
    code = mailer.last_otp_for(email.strip().lower())
    sub_resp = client.post(
        "/api/public/submissions",
        json={
            "email": email,
            "otp_code": code,
            "nickname": nickname,
            "short_description": short_desc,
            "detailed_description": detailed_desc,
        },
    )
    return sub_resp


def test_derangement_properties():
    with pytest.raises(MatchingError):
        generate_derangement([])
    with pytest.raises(MatchingError):
        generate_derangement([1])

    for n in [2, 3, 5, 11, 20]:
        items = list(range(n))
        for _ in range(30):
            pairs = generate_derangement(items)
            assert len(pairs) == n
            givers = [g for g, _ in pairs]
            receivers = [r for _, r in pairs]
            assert set(givers) == set(items)
            assert set(receivers) == set(items)
            assert all(g != r for g, r in pairs)


def test_cors_origin_normalization(env):
    _, settings, _ = env
    assert "https://example.github.io" in settings.cors_origin_list


def test_full_gift_exchange_lifecycle(env):
    client, settings, mailer = env
    admin_hdr = _admin_headers(client)

    # 1. Public status starts open with 0 approved
    status = client.get("/api/public/status").json()
    assert status["phase"] == "open"
    assert status["approved_count"] == 0
    assert status["approved_nicknames"] == []
    assert status["event_location"] == "公能楼 A203"

    # 2. Three users submit gifts (case-insensitive email normalization)
    r1 = _submit_user(client, mailer, "Alice@Example.com", "Alice", "温暖毛线围巾", "手工编织米白色羊绒围巾，全新未拆封，预算80元")
    assert r1.status_code == 200
    r2 = _submit_user(client, mailer, "bob@example.com", "Bob", "手冲咖啡礼盒", "精品挂耳手冲咖啡套装配陶瓷杯，全新密封")
    assert r2.status_code == 200
    r3 = _submit_user(client, mailer, "carol@example.com", "Carol", "圣诞香薰蜡烛", "松木肉桂味大豆蜡香薰礼盒")
    assert r3.status_code == 200

    # Submission confirmation emails should be sent with nickname, gift description, and Secret Santas branding
    sub_confirm_emails = [
        m for m in mailer.sent if m["subject"] == "🎄 叮咚！你的圣诞礼物报名已送达！"
    ]
    assert len(sub_confirm_emails) == 3
    alice_confirm = [m for m in sub_confirm_emails if m["to"] == "alice@example.com"][0]
    assert "Hi Alice！" in alice_confirm["text"]
    assert "温暖毛线围巾" in alice_confirm["text"]
    assert "等待审核 ⏳" in alice_confirm["text"]
    assert "—— Secret Santas" in alice_confirm["text"]
    assert settings.frontend_url in alice_confirm["text"]

    # 3. Admin inspects submissions (sees detailed_description)
    overview = client.get("/api/admin/overview", headers=admin_hdr).json()
    assert overview["pending_count"] == 3
    by_email = {s["email"]: s for s in overview["submissions"]}
    assert "手工编织" in by_email["alice@example.com"]["detailed_description"]

    # 4. Admin rejects Carol with reason, approves Alice and Bob
    rej = client.post(
        f"/api/admin/submissions/{by_email['carol@example.com']['id']}/reject",
        headers=admin_hdr,
        json={"reason": "请补充礼物的具体品牌和全新状态说明"},
    )
    assert rej.status_code == 200
    assert rej.json()["mail_sent"] is True
    assert any(
        m["to"] == "carol@example.com"
        and m["subject"] == "💌 来自 Secret Santas 的一条小小提醒！"
        and "请补充礼物的具体品牌和全新状态说明" in m["text"]
        and "—— Secret Santas" in m["text"]
        for m in mailer.sent
    )

    for em in ("alice@example.com", "bob@example.com"):
        app_resp = client.post(
            f"/api/admin/submissions/{by_email[em]['id']}/approve",
            headers=admin_hdr,
        )
        assert app_resp.status_code == 200
        assert app_resp.json()["mail_sent"] is True

    approved_emails = [
        m for m in mailer.sent if m["subject"] == "🎉 恭喜！你已成功加入圣诞礼物交换计划！"
    ]
    assert len(approved_emails) == 2
    assert any("Hi Alice！" in m["text"] and "公能楼 A203" in m["text"] for m in approved_emails)

    # Approved count should now be 2 and nicknames should only include approved users
    status_after_two = client.get("/api/public/status").json()
    assert status_after_two["approved_count"] == 2
    assert set(status_after_two["approved_nicknames"]) == {"Alice", "Bob"}

    # 5. Rejected user Carol checks status via OTP, then resubmits overwriting old record
    q_otp = client.post("/api/public/otp/send", json={"email": "carol@example.com", "purpose": "query"})
    assert q_otp.status_code == 200
    q_res = client.post(
        "/api/public/query",
        json={"email": "carol@example.com", "otp_code": mailer.last_otp_for("carol@example.com")},
    )
    assert q_res.status_code == 200
    assert q_res.json()["submission"]["status"] == "rejected"
    assert q_res.json()["submission"]["rejection_reason"] == "请补充礼物的具体品牌和全新状态说明"
    assert q_res.json()["match"] is None

    # Wait-free cooldown bypass in test: inspect directly or adjust cooldown on settings
    settings.otp_cooldown_seconds = 0
    resub = _submit_user(
        client,
        mailer,
        "carol@example.com",
        "Carol-New",
        "松木香薰礼盒",
        "全新未拆封北欧松木香薰蜡烛礼盒，官方旗舰店购入，预算100元",
    )
    assert resub.status_code == 200
    assert resub.json()["submission"]["status"] == "pending"
    assert resub.json()["submission"]["nickname"] == "Carol-New"

    # Verify overwrite (still only 3 total rows, no duplicates)
    overview2 = client.get("/api/admin/overview", headers=admin_hdr).json()
    assert len(overview2["submissions"]) == 3
    carol_row = [s for s in overview2["submissions"] if s["email"] == "carol@example.com"][0]
    assert carol_row["rejection_reason"] is None

    # 6. Move deadline to the past while reveal_time stays in future -> waiting phase
    now = utc_now().astimezone(SHANGHAI_TZ)
    upd = client.put(
        "/api/admin/settings",
        headers=admin_hdr,
        json={
            "submission_deadline": (now - timedelta(hours=2)).isoformat(),
            "reveal_time": (now + timedelta(hours=4)).isoformat(),
            "event_location": "公能楼 A203",
        },
    )
    assert upd.status_code == 200
    assert client.get("/api/public/status").json()["phase"] == "waiting"

    # New submission blocked after deadline
    blocked = client.post("/api/public/otp/send", json={"email": "dave@example.com", "purpose": "submit"})
    assert blocked.status_code == 400

    # Admin CAN still approve pending Carol after deadline!
    app_carol = client.post(f"/api/admin/submissions/{carol_row['id']}/approve", headers=admin_hdr)
    assert app_carol.status_code == 200
    assert client.get("/api/public/status").json()["approved_count"] == 3

    # 7. Admin triggers manual matching
    match_resp = client.post("/api/admin/match", headers=admin_hdr, json={})
    assert match_resp.status_code == 200
    assert match_resp.json()["matched_count"] == 3

    # Before reveal_time, querying MUST NOT leak match info
    client.post("/api/public/otp/send", json={"email": "alice@example.com", "purpose": "query"})
    pre_reveal_q = client.post(
        "/api/public/query",
        json={"email": "alice@example.com", "otp_code": mailer.last_otp_for("alice@example.com")},
    )
    assert pre_reveal_q.status_code == 200
    assert pre_reveal_q.json()["phase"] == "waiting"
    assert pre_reveal_q.json()["match"] is None

    # 8. Move reveal_time to the past -> revealed phase!
    upd2 = client.put(
        "/api/admin/settings",
        headers=admin_hdr,
        json={
            "submission_deadline": (now - timedelta(hours=4)).isoformat(),
            "reveal_time": (now - timedelta(minutes=5)).isoformat(),
            "event_location": "公能楼 A203",
        },
    )
    assert upd2.status_code == 200
    assert client.get("/api/public/status").json()["phase"] == "revealed"

    # Dispatch reveal emails (should send 3 emails, none leaking recipient/giver details)
    notify_res = asyncio.run(dispatch_pending_reveal_emails(settings, mailer, force=False))
    assert notify_res.sent_count == 3
    assert notify_res.failed_count == 0
    reveal_emails = [
        m for m in mailer.sent if m["subject"] == "🎁 It's Time! 圣诞礼物抽签正式开始！"
    ]
    assert len(reveal_emails) == 3
    for rm in reveal_emails:
        assert "围巾" not in rm["text"]
        assert "咖啡" not in rm["text"]
        assert "香薰" not in rm["text"]
        assert "立即抽签" in rm["text"]
        assert "—— Secret Santas" in rm["text"]

    # Calling notify again is idempotent (0 newly sent, 3 already notified)
    notify_res2 = client.post("/api/admin/notify-reveal", headers=admin_hdr).json()
    assert notify_res2["sent_count"] == 0
    assert notify_res2["already_notified_count"] == 3

    # 9. Each participant queries their reveal result via OTP
    # Verify Plan A: give_to (nickname, email) & receive_from (nickname, email, short_description)
    # Never exposes detailed_description!
    givers_seen = set()
    receivers_seen = set()
    for em in ("alice@example.com", "bob@example.com", "carol@example.com"):
        client.post("/api/public/otp/send", json={"email": em, "purpose": "query"})
        qr = client.post(
            "/api/public/query",
            json={"email": em, "otp_code": mailer.last_otp_for(em)},
        )
        assert qr.status_code == 200
        data = qr.json()
        assert data["phase"] == "revealed"
        assert data["match"] is not None
        give_to = data["match"]["give_to"]
        receive_from = data["match"]["receive_from"]
        assert give_to["email"] != em
        assert receive_from["email"] != em
        assert "short_description" in receive_from
        assert "detailed_description" not in receive_from
        assert "short_description" not in give_to
        receivers_seen.add(give_to["email"])
        givers_seen.add(receive_from["email"])

    assert givers_seen == {"alice@example.com", "bob@example.com", "carol@example.com"}
    assert receivers_seen == {"alice@example.com", "bob@example.com", "carol@example.com"}

    # After reveal, modifying approval status or re-matching is forbidden
    lock_resp = client.post("/api/admin/match", headers=admin_hdr, json={})
    assert lock_resp.status_code == 400


def test_otp_security_and_delivery_rollback(env):
    client, _, mailer = env

    # Simulated mail delivery failure rolls back OTP cooldown so user can retry immediately
    mailer.fail_next = True
    failed = client.post("/api/public/otp/send", json={"email": "retry@example.com", "purpose": "submit"})
    assert failed.status_code == 502

    ok = client.post("/api/public/otp/send", json={"email": "retry@example.com", "purpose": "submit"})
    assert ok.status_code == 200

    # Wrong OTP fails and decrements attempts; valid OTP works once and cannot be reused
    bad = client.post(
        "/api/public/submissions",
        json={
            "email": "retry@example.com",
            "otp_code": "000000" if mailer.last_otp_for("retry@example.com") != "000000" else "111111",
            "nickname": "Tester",
            "short_description": "礼物",
            "detailed_description": "礼物详情",
        },
    )
    assert bad.status_code == 400

    good_code = mailer.last_otp_for("retry@example.com")
    good = client.post(
        "/api/public/submissions",
        json={
            "email": "retry@example.com",
            "otp_code": good_code,
            "nickname": "Tester",
            "short_description": "礼物",
            "detailed_description": "礼物详情",
        },
    )
    assert good.status_code == 200


def test_admin_auth_guards(env):
    client, _, _ = env
    assert client.get("/api/admin/overview").status_code == 401
    assert client.post("/api/admin/login", json={"password": "wrong"}).status_code == 401
    assert (
        client.get("/api/admin/overview", headers={"Authorization": "Bearer fake.token"}).status_code
        == 401
    )


def test_himalaya_mailer_command_and_post_match_invalidation(env, monkeypatch):
    import subprocess
    from types import SimpleNamespace

    client, settings, mailer = env
    admin_hdr = _admin_headers(client)

    # Verify himalaya CLI command construction and MIME payload via subprocess mock
    captured: dict = {}

    def fake_run(cmd, input, capture_output, timeout, check):
        captured["cmd"] = cmd
        captured["input"] = input
        return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    himalaya_settings = Settings(
        mail_backend="himalaya",
        mail_from="santa@outlook.com",
        mail_from_name="Santa",
        himalaya_bin="/usr/local/bin/himalaya",
        himalaya_account="outlook-main",
        himalaya_config="/etc/himalaya/config.toml",
    )
    h_mailer = Mailer(himalaya_settings)
    asyncio.run(h_mailer.send_otp("student@example.com", "123456", "submit"))
    assert captured["cmd"] == [
        "/usr/local/bin/himalaya",
        "-c",
        "/etc/himalaya/config.toml",
        "message",
        "send",
        "-a",
        "outlook-main",
    ]
    assert b"student@example.com" in captured["input"]
    assert b"From: Santa <santa@outlook.com>" in captured["input"]
    assert b"multipart/related" in captured["input"]
    assert b"Content-ID: <gift-exchange-hero@nkisc-christmas>" in captured["input"]
    assert b"Content-Type: image/jpeg" in captured["input"]
    assert b"cid:gift-exchange-hero@nkisc-christmas" in captured["input"]

    # Verify approving a new submission after unrevealed manual match clears stale match
    _submit_user(client, mailer, "u1@example.com", "U1", "礼1", "详1")
    _submit_user(client, mailer, "u2@example.com", "U2", "礼2", "详2")
    _submit_user(client, mailer, "u3@example.com", "U3", "礼3", "详3")

    subs = {s["email"]: s["id"] for s in client.get("/api/admin/overview", headers=admin_hdr).json()["submissions"]}
    client.post(f"/api/admin/submissions/{subs['u1@example.com']}/approve", headers=admin_hdr)
    client.post(f"/api/admin/submissions/{subs['u2@example.com']}/approve", headers=admin_hdr)

    # Match with allow_before_deadline and allow_with_pending
    m = client.post(
        "/api/admin/match",
        headers=admin_hdr,
        json={"allow_before_deadline": True, "allow_with_pending": True},
    )
    assert m.status_code == 200
    assert m.json()["matched_count"] == 2

    # Approving u3 invalidates stale unrevealed match
    app3 = client.post(f"/api/admin/submissions/{subs['u3@example.com']}/approve", headers=admin_hdr)
    assert app3.status_code == 200
    assert app3.json()["cleared_matching"] is True
    ov = client.get("/api/admin/overview", headers=admin_hdr).json()
    assert ov["matched_count"] == 0
    assert ov["matching_generated_at"] is None


def test_submission_image_upload_validation_admin_view_and_cleanup(env):
    from pathlib import Path

    client, settings, mailer = env
    settings.otp_cooldown_seconds = 0
    admin_hdr = _admin_headers(client)
    upload_dir = Path(settings.upload_dir)

    tiny_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    tiny_jpg = b"\xff\xd8\xff\xe0" + b"\x00" * 32
    tiny_webp = b"RIFF\x18\x00\x00\x00WEBP" + b"\x00" * 16

    def get_submit_otp(email: str) -> str:
        r = client.post("/api/public/otp/send", json={"email": email, "purpose": "submit"})
        assert r.status_code == 200, r.text
        return mailer.last_otp_for(email.lower())

    # 1. Rejects > 5 images
    code = get_submit_otp("imglimit@example.com")
    six_files = [("images", (f"p{i}.png", tiny_png, "image/png")) for i in range(6)]
    r_too_many = client.post(
        "/api/public/submissions",
        data={
            "email": "imglimit@example.com",
            "otp_code": code,
            "nickname": "Limit",
            "short_description": "简短",
            "detailed_description": "详细",
        },
        files=six_files,
    )
    assert r_too_many.status_code == 400
    assert "5" in r_too_many.json()["detail"]

    # 2. Rejects > 10MB image
    oversized = b"\x89PNG\r\n\x1a\n" + b"a" * (10 * 1024 * 1024)
    r_big = client.post(
        "/api/public/submissions",
        data={
            "email": "imglimit@example.com",
            "otp_code": code,
            "nickname": "Limit",
            "short_description": "简短",
            "detailed_description": "详细",
        },
        files=[("images", ("huge.png", oversized, "image/png"))],
    )
    assert r_big.status_code == 400
    assert "10 MB" in r_big.json()["detail"]

    # 3. Rejects non-image disguised as .jpg
    r_fake = client.post(
        "/api/public/submissions",
        data={
            "email": "imglimit@example.com",
            "otp_code": code,
            "nickname": "Limit",
            "short_description": "简短",
            "detailed_description": "详细",
        },
        files=[("images", ("evil.jpg", b"<script>alert(1)</script>", "image/jpeg"))],
    )
    assert r_fake.status_code == 400

    # 4. Failed OTP writes zero files to upload_dir
    r_bad_otp = client.post(
        "/api/public/submissions",
        data={
            "email": "imglimit@example.com",
            "otp_code": "000000" if code != "000000" else "111111",
            "nickname": "Limit",
            "short_description": "简短",
            "detailed_description": "详细",
        },
        files=[("images", ("ok.png", tiny_png, "image/png"))],
    )
    assert r_bad_otp.status_code == 400
    assert not upload_dir.exists() or list(upload_dir.iterdir()) == []

    # 5. Valid multipart submission with 2 images succeeds
    r_ok = client.post(
        "/api/public/submissions",
        data={
            "email": "imglimit@example.com",
            "otp_code": code,
            "nickname": "PhotoGiver",
            "short_description": "手作相框",
            "detailed_description": "附两张实物图供审核",
        },
        files=[
            ("images", ("front.png", tiny_png, "image/png")),
            ("images", ("back.jpg", tiny_jpg, "image/jpeg")),
        ],
    )
    assert r_ok.status_code == 200, r_ok.text
    assert r_ok.json()["submission"]["image_count"] == 2
    stored_initial = set(p.name for p in upload_dir.iterdir())
    assert len(stored_initial) == 2

    # 6. Admin sees images in overview and can fetch bytes; unauthenticated gets 401
    ov = client.get("/api/admin/overview", headers=admin_hdr).json()
    sub = [s for s in ov["submissions"] if s["email"] == "imglimit@example.com"][0]
    assert len(sub["images"]) == 2
    img0_id = sub["images"][0]["id"]

    assert client.get(f"/api/admin/images/{img0_id}").status_code == 401
    img_resp = client.get(f"/api/admin/images/{img0_id}", headers=admin_hdr)
    assert img_resp.status_code == 200
    assert img_resp.content == tiny_png
    assert img_resp.headers["content-type"].startswith("image/png")
    assert img_resp.headers["x-content-type-options"] == "nosniff"

    # 7. Reject and overwrite submission -> old images cleaned up from disk, new image persisted
    rej = client.post(
        f"/api/admin/submissions/{sub['id']}/reject",
        headers=admin_hdr,
        json={"reason": "请补充包装照片"},
    )
    assert rej.status_code == 200

    code2 = get_submit_otp("imglimit@example.com")
    r_resub = client.post(
        "/api/public/submissions",
        data={
            "email": "imglimit@example.com",
            "otp_code": code2,
            "nickname": "PhotoGiver",
            "short_description": "手作相框礼盒",
            "detailed_description": "已重新拍摄包装图",
        },
        files=[("images", ("wrapped.webp", tiny_webp, "image/webp"))],
    )
    assert r_resub.status_code == 200
    assert r_resub.json()["submission"]["image_count"] == 1

    stored_after = set(p.name for p in upload_dir.iterdir())
    assert len(stored_after) == 1
    assert stored_after.isdisjoint(stored_initial)
    assert client.get(f"/api/admin/images/{img0_id}", headers=admin_hdr).status_code == 404

    ov2 = client.get("/api/admin/overview", headers=admin_hdr).json()
    sub2 = [s for s in ov2["submissions"] if s["email"] == "imglimit@example.com"][0]
    assert len(sub2["images"]) == 1
    new_img_resp = client.get(f"/api/admin/images/{sub2['images'][0]['id']}", headers=admin_hdr)
    assert new_img_resp.status_code == 200
    assert new_img_resp.content == tiny_webp
    assert new_img_resp.headers["content-type"].startswith("image/webp")


def test_edit_pending_and_approved_submissions_requires_rereview(env):
    from pathlib import Path

    client, settings, mailer = env
    settings.otp_cooldown_seconds = 0
    admin_hdr = _admin_headers(client)
    upload_dir = Path(settings.upload_dir)
    tiny_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    tiny_jpg = b"\xff\xd8\xff\xe0" + b"\x00" * 32

    # 1. Initial submission with an image -> pending
    otp1 = client.post("/api/public/otp/send", json={"email": "editme@example.com", "purpose": "submit"})
    assert otp1.status_code == 200
    r1 = client.post(
        "/api/public/submissions",
        data={
            "email": "editme@example.com",
            "otp_code": mailer.last_otp_for("editme@example.com"),
            "nickname": "OldNick",
            "short_description": "旧礼物",
            "detailed_description": "旧礼物详细说明",
        },
        files=[("images", ("old.png", tiny_png, "image/png"))],
    )
    assert r1.status_code == 200
    assert r1.json()["submission"]["status"] == "pending"
    initial_files = set(p.name for p in upload_dir.iterdir())
    assert len(initial_files) == 1

    # 2. Edit while pending -> allowed, overwrites record & cleans up old image
    otp2 = client.post("/api/public/otp/send", json={"email": "editme@example.com", "purpose": "submit"})
    assert otp2.status_code == 200
    assert "覆盖" in otp2.json()["message"]
    r2 = client.post(
        "/api/public/submissions",
        data={
            "email": "editme@example.com",
            "otp_code": mailer.last_otp_for("editme@example.com"),
            "nickname": "PendingNick",
            "short_description": "修改后的待审礼物",
            "detailed_description": "修改后的详细说明",
        },
        files=[("images", ("new.jpg", tiny_jpg, "image/jpeg"))],
    )
    assert r2.status_code == 200
    assert r2.json()["submission"]["status"] == "pending"
    assert r2.json()["submission"]["nickname"] == "PendingNick"
    after_pending_edit_files = set(p.name for p in upload_dir.iterdir())
    assert len(after_pending_edit_files) == 1
    assert after_pending_edit_files.isdisjoint(initial_files)

    # 3. Admin approves -> appears in public approved count & nicknames
    ov = client.get("/api/admin/overview", headers=admin_hdr).json()
    assert len(ov["submissions"]) == 1
    sub_id = ov["submissions"][0]["id"]
    app_resp = client.post(f"/api/admin/submissions/{sub_id}/approve", headers=admin_hdr)
    assert app_resp.status_code == 200

    pub_before = client.get("/api/public/status").json()
    assert pub_before["approved_count"] == 1
    assert pub_before["approved_nicknames"] == ["PendingNick"]

    # 4. Edit while approved -> allowed before deadline, resets status to pending & removes from approved list
    otp3 = client.post("/api/public/otp/send", json={"email": "editme@example.com", "purpose": "submit"})
    assert otp3.status_code == 200
    assert "重新审核" in otp3.json()["message"]
    r3 = client.post(
        "/api/public/submissions",
        json={
            "email": "editme@example.com",
            "otp_code": mailer.last_otp_for("editme@example.com"),
            "nickname": "UpdatedNick",
            "short_description": "更换后的全新礼物",
            "detailed_description": "更换后的详细说明",
        },
    )
    assert r3.status_code == 200
    assert r3.json()["submission"]["status"] == "pending"
    assert r3.json()["submission"]["nickname"] == "UpdatedNick"
    assert r3.json()["submission"]["image_count"] == 0
    assert "重置" in r3.json()["message"]
    assert list(upload_dir.iterdir()) == []

    # Immediately removed from public approved count & nicknames
    pub_after = client.get("/api/public/status").json()
    assert pub_after["approved_count"] == 0
    assert pub_after["approved_nicknames"] == []

    # Admin sees only 1 row, back in pending with reviewed_at cleared
    ov2 = client.get("/api/admin/overview", headers=admin_hdr).json()
    assert len(ov2["submissions"]) == 1
    assert ov2["pending_count"] == 1
    assert ov2["approved_count"] == 0
    assert ov2["submissions"][0]["status"] == "pending"
    assert ov2["submissions"][0]["reviewed_at"] is None
    assert ov2["submissions"][0]["short_description"] == "更换后的全新礼物"

    # Confirmation email sent for each of the 3 submissions
    confirm_emails = [
        m for m in mailer.sent
        if m["to"] == "editme@example.com" and m["subject"] == "🎄 叮咚！你的圣诞礼物报名已送达！"
    ]
    assert len(confirm_emails) == 3
    assert "更换后的全新礼物" in confirm_emails[-1]["text"]

    # 5. Admin re-approves, then after deadline editing is blocked
    assert client.post(f"/api/admin/submissions/{sub_id}/approve", headers=admin_hdr).status_code == 200
    assert client.get("/api/public/status").json()["approved_nicknames"] == ["UpdatedNick"]

    now = utc_now().astimezone(SHANGHAI_TZ)
    client.put(
        "/api/admin/settings",
        headers=admin_hdr,
        json={
            "submission_deadline": (now - timedelta(hours=1)).isoformat(),
            "reveal_time": (now + timedelta(hours=4)).isoformat(),
            "event_location": "公能楼 A205",
        },
    )
    blocked_otp = client.post("/api/public/otp/send", json={"email": "editme@example.com", "purpose": "submit"})
    assert blocked_otp.status_code == 400

