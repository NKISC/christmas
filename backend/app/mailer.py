from __future__ import annotations

import asyncio
import html
import logging
import smtplib
import subprocess
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from functools import lru_cache
from pathlib import Path

from .config import Settings, format_display_time

logger = logging.getLogger("christmas.mailer")

HERO_BANNER_CID = "gift-exchange-hero@nkisc-christmas"
HERO_BANNER_PATH = Path(__file__).resolve().parent / "assets" / "email-hero-banner.jpg"


@lru_cache(maxsize=1)
def _load_hero_banner_bytes() -> bytes | None:
    try:
        return HERO_BANNER_PATH.read_bytes()
    except OSError:
        logger.warning(
            "Hero banner asset missing at %s; falling back to text header.",
            HERO_BANNER_PATH,
        )
        return None


class MailDeliveryError(RuntimeError):
    """Raised when an outgoing email cannot be delivered."""


class Mailer:
    """
    Pluggable email dispatcher supporting:
      - `himalaya`: invokes `himalaya message send` via stdin (ideal for Outlook OAuth2)
      - `smtp`: direct SMTP over STARTTLS or SSL
      - `console`: prints messages to stdout/logs (local dev & testing)
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        # Limit concurrent CLI / SMTP connections to avoid Outlook throttling.
        self._semaphore = asyncio.Semaphore(2)

    def _build_message(
        self,
        to_email: str,
        subject: str,
        text_body: str,
        html_body: str,
    ) -> EmailMessage:
        msg = EmailMessage()
        msg["From"] = formataddr((self.settings.mail_from_name, self.settings.mail_from))
        msg["To"] = to_email
        msg["Subject"] = subject
        msg["Date"] = formatdate(localtime=True)
        msg["Message-ID"] = make_msgid()
        msg.set_content(text_body, subtype="plain", charset="utf-8")
        msg.add_alternative(html_body, subtype="html", charset="utf-8")
        banner_bytes = _load_hero_banner_bytes()
        if banner_bytes and f"cid:{HERO_BANNER_CID}" in html_body:
            html_part = msg.get_payload()[1]
            html_part.add_related(
                banner_bytes,
                maintype="image",
                subtype="jpeg",
                cid=f"<{HERO_BANNER_CID}>",
                filename="gift-exchange-hero.jpg",
                disposition="inline",
            )
        return msg

    def _send_via_himalaya_sync(self, msg: EmailMessage) -> None:
        cmd: list[str] = [self.settings.himalaya_bin]
        if self.settings.himalaya_config:
            cmd.extend(["-c", self.settings.himalaya_config])
        cmd.extend(["message", "send"])
        if self.settings.himalaya_account:
            cmd.extend(["-a", self.settings.himalaya_account])

        try:
            proc = subprocess.run(
                cmd,
                input=msg.as_bytes(),
                capture_output=True,
                timeout=30,
                check=False,
            )
        except FileNotFoundError as exc:
            raise MailDeliveryError(
                f"找不到 himalaya 可执行文件：{self.settings.himalaya_bin}"
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise MailDeliveryError("himalaya 发送邮件超时（>30s）。") from exc
        except OSError as exc:
            raise MailDeliveryError(f"调用 himalaya 失败：{exc}") from exc

        if proc.returncode != 0:
            stderr = proc.stderr.decode("utf-8", errors="replace").strip()
            stdout = proc.stdout.decode("utf-8", errors="replace").strip()
            detail = stderr or stdout or f"exit code {proc.returncode}"
            raise MailDeliveryError(f"himalaya 发送失败：{detail}")

    def _send_via_smtp_sync(self, msg: EmailMessage) -> None:
        host = self.settings.smtp_host
        port = self.settings.smtp_port
        try:
            if self.settings.smtp_use_ssl:
                with smtplib.SMTP_SSL(host, port, timeout=30) as server:
                    if self.settings.smtp_username:
                        server.login(self.settings.smtp_username, self.settings.smtp_password)
                    server.send_message(msg)
            else:
                with smtplib.SMTP(host, port, timeout=30) as server:
                    server.ehlo()
                    if self.settings.smtp_use_tls:
                        server.starttls()
                        server.ehlo()
                    if self.settings.smtp_username:
                        server.login(self.settings.smtp_username, self.settings.smtp_password)
                    server.send_message(msg)
        except Exception as exc:
            raise MailDeliveryError(f"SMTP 发送失败：{exc}") from exc

    async def send_email(
        self,
        to_email: str,
        subject: str,
        text_body: str,
        html_body: str,
    ) -> None:
        backend = self.settings.mail_backend.strip().lower()
        msg = self._build_message(to_email, subject, text_body, html_body)

        async with self._semaphore:
            if backend == "console":
                logger.info(
                    "\n========== [MAIL CONSOLE] ==========\n"
                    "To: %s\nSubject: %s\n\n%s\n"
                    "====================================",
                    to_email,
                    subject,
                    text_body,
                )
                return
            if backend == "himalaya":
                await asyncio.to_thread(self._send_via_himalaya_sync, msg)
                return
            if backend == "smtp":
                await asyncio.to_thread(self._send_via_smtp_sync, msg)
                return
            raise MailDeliveryError(f"不支持的邮件后端配置：{backend}")

    def _wrap_html(self, body_html: str) -> str:
        if _load_hero_banner_bytes() is not None:
            header_html = (
                f'<div style="background-color:#7d0912;line-height:0;font-size:0;">'
                f'<img src="cid:{HERO_BANNER_CID}" alt="Gift Exchange" width="540" '
                f'style="display:block;width:100%;max-width:540px;height:auto;border:0;outline:none;text-decoration:none;" />'
                f'</div>'
            )
        else:
            header_html = (
                '<div style="background:linear-gradient(135deg,#7a0a12,#a8131d);padding:28px 24px;text-align:center;">'
                '<div style="color:#f7d271;font-size:28px;font-weight:700;letter-spacing:1px;">Gift Exchange</div>'
                '</div>'
            )

        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:24px;background-color:#2c0408;font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;">
  <div style="max-width:540px;margin:0 auto;background:#fffaf5;border-radius:16px;overflow:hidden;border:1px solid #e7c98f;">
    {header_html}
    <div style="padding:28px 26px;color:#3b1619;font-size:15px;line-height:1.85;">
      {body_html}
    </div>
    <div style="padding:16px 26px;background:#faf1e6;color:#8c635c;font-size:12px;text-align:center;">
      此邮件由 Secret Santas 圣诞礼物交换系统自动发送，请勿直接回复。
    </div>
  </div>
</body>
</html>"""

    async def send_otp(self, to_email: str, code: str, purpose: str) -> None:
        action_label = "提交圣诞礼物报名" if purpose == "submit" else "查询审核状态 / 参与圣诞抽签"
        ttl_minutes = max(1, self.settings.otp_ttl_seconds // 60)
        subject = f"🔐 叮咚！你的圣诞礼物交换验证码：{code}"
        text_body = (
            f"Hi！\n\n"
            f"Secret Santas 的圣诞工作室收到你的验证请求啦！🎅\n"
            f"你正在进行「{action_label}」操作，本次专属邮箱验证码为：\n\n"
            f"    {code}\n\n"
            f"⏳ 验证码将在 {ttl_minutes} 分钟内有效，且仅可使用一次，请勿泄露给他人噢～\n"
            f"如果不是你本人操作，直接忽略这封邮件就好啦！\n\n"
            f"祝你收获满满的圣诞惊喜！✨\n"
            f"—— Secret Santas\n"
        )
        html_body = self._wrap_html(
            f"""
            <p style="margin:0 0 12px;">Hi！</p>
            <p style="margin:0 0 14px;">Secret Santas 的圣诞工作室收到你的验证请求啦！🎅<br>
            你正在进行 <strong>{html.escape(action_label)}</strong> 操作，本次专属邮箱验证码为：</p>
            <div style="margin:20px 0;padding:18px;background:#fff1e0;border:1px dashed #c88d3a;border-radius:12px;text-align:center;">
              <span style="font-size:32px;font-weight:700;letter-spacing:8px;color:#8d0e17;">{html.escape(code)}</span>
            </div>
            <p style="margin:0 0 12px;color:#6e4947;font-size:13px;">⏳ 验证码将在 <strong>{ttl_minutes} 分钟</strong>内有效，且仅可使用一次，请勿泄露给他人噢～<br>
            如果不是你本人操作，直接忽略这封邮件就好啦！</p>
            <p style="margin:18px 0 0;">祝你收获满满的圣诞惊喜！✨<br><strong>—— Secret Santas</strong></p>
            """,
        )
        await self.send_email(to_email, subject, text_body, html_body)

    async def send_submission_received(
        self,
        to_email: str,
        nickname: str,
        short_description: str,
        deadline_iso: str,
    ) -> None:
        deadline_str = format_display_time(deadline_iso)
        website_url = self.settings.frontend_url
        subject = "🎄 叮咚！你的圣诞礼物报名已送达！"
        text_body = (
            f"Hi {nickname}！\n\n"
            f"你的圣诞礼物报名已经成功送达 Secret Santas 的圣诞工作室啦！🎅\n"
            f"我们已经收到了你的礼物信息，接下来，小编们会认真审核你的礼物，确保每一位参与者都能收获一份不错的圣诞惊喜！\n\n"
            f"你的报名信息：\n"
            f"昵称：{nickname}\n"
            f"礼物描述：{short_description}\n"
            f"当前状态：等待审核 ⏳\n\n"
            f"请耐心等待审核结果，并记得留意邮箱噢～\n"
            f"如果突然发现了更棒的礼物，或者想修改报名信息，也可以在 {deadline_str} 前登录网站进行修改。\n\n"
            f"🎁 活动网站：{website_url}\n\n"
            f"期待与你一起度过一个充满惊喜的圣诞节！\n"
            f"Merry Christmas in advance! 🎄\n"
            f"—— Secret Santas\n"
        )
        html_body = self._wrap_html(
            f"""
            <p style="margin:0 0 12px;">Hi <strong>{html.escape(nickname)}</strong>！</p>
            <p style="margin:0 0 14px;">你的圣诞礼物报名已经成功送达 Secret Santas 的圣诞工作室啦！🎅<br>
            我们已经收到了你的礼物信息，接下来，小编们会认真审核你的礼物，确保每一位参与者都能收获一份不错的圣诞惊喜！</p>
            <div style="padding:14px 16px;background:#faf0e4;border-left:4px solid #c88d3a;border-radius:8px;margin:16px 0;">
              <div style="font-weight:600;color:#8d0e17;margin-bottom:6px;">你的报名信息</div>
              <p style="margin:4px 0;"><strong>昵称：</strong>{html.escape(nickname)}</p>
              <p style="margin:4px 0;"><strong>礼物描述：</strong>{html.escape(short_description)}</p>
              <p style="margin:4px 0 0;"><strong>当前状态：</strong>等待审核 ⏳</p>
            </div>
            <p style="margin:14px 0 10px;">请耐心等待审核结果，并记得留意邮箱噢～<br>
            如果突然发现了更棒的礼物，或者想修改报名信息，也可以在 <strong>{html.escape(deadline_str)}</strong> 前登录网站进行修改。</p>
            <p style="margin:18px 0;text-align:center;">
              <a href="{html.escape(website_url)}" style="display:inline-block;padding:10px 24px;background:#9c111b;color:#fff7e6;text-decoration:none;border-radius:999px;font-weight:600;">🎁 前往活动网站</a>
            </p>
            <p style="margin:16px 0 0;">期待与你一起度过一个充满惊喜的圣诞节！<br>
            Merry Christmas in advance! 🎄<br>
            <strong>—— Secret Santas</strong></p>
            """,
        )
        await self.send_email(to_email, subject, text_body, html_body)

    async def send_review_approved(
        self,
        to_email: str,
        nickname: str,
        short_description: str,
        reveal_time_iso: str,
        event_location: str,
        deadline_iso: str | None = None,
    ) -> None:
        reveal_str = format_display_time(reveal_time_iso)
        deadline_hint = (
            f"在 {format_display_time(deadline_iso)} 前"
            if deadline_iso
            else "在报名截止前"
        )
        loc_line = f"\n📍 地点：{event_location}" if event_location else ""
        loc_html = (
            f"<p style='margin:6px 0 0;'>📍 <strong>地点：</strong>{html.escape(event_location)}</p>"
            if event_location
            else ""
        )
        subject = "🎉 恭喜！你已成功加入圣诞礼物交换计划！"
        text_body = (
            f"Hi {nickname}！\n\n"
            f"好消息！你的礼物已经顺利通过了 Secret Santas 的审核！\n"
            f"恭喜你正式加入我们的圣诞礼物交换计划！🥳\n"
            f"现在，距离收获你的神秘圣诞礼物又近了一步！\n\n"
            f"请查收你的圣诞活动邀请函：\n"
            f"🎄 活动：Christmas Gift Exchange Activity\n"
            f"📅 时间：{reveal_str}{loc_line}\n"
            f"🎁 入场装备：你精心准备的圣诞礼物\n\n"
            f"活动当天，请带上你的礼物准时到场，并登录我们的专属网站进行抽签。命运将决定你的礼物会被送到哪位幸运儿手中！\n"
            f"当然，你也会收到另一位神秘参与者精心准备的礼物～\n"
            f"如果想更换礼物，请记得{deadline_hint}修改信息，并重新通过审核。\n"
            f"至于你会收到什么礼物嘛……暂时保密！🤫\n\n"
            f"See you on Christmas Day!\n"
            f"—— Secret Santas\n"
        )
        html_body = self._wrap_html(
            f"""
            <p style="margin:0 0 12px;">Hi <strong>{html.escape(nickname)}</strong>！</p>
            <p style="margin:0 0 14px;">好消息！你的礼物已经顺利通过了 Secret Santas 的审核！<br>
            恭喜你正式加入我们的圣诞礼物交换计划！🥳<br>
            现在，距离收获你的神秘圣诞礼物又近了一步！</p>
            <div style="padding:16px 18px;background:#faf0e4;border-left:4px solid #a8131d;border-radius:8px;margin:16px 0;">
              <div style="font-weight:600;color:#8d0e17;margin-bottom:8px;">请查收你的圣诞活动邀请函</div>
              <p style="margin:0;">🎄 <strong>活动：</strong>Christmas Gift Exchange Activity</p>
              <p style="margin:6px 0 0;">📅 <strong>时间：</strong>{html.escape(reveal_str)}</p>
              {loc_html}
              <p style="margin:6px 0 0;">🎁 <strong>入场装备：</strong>你精心准备的圣诞礼物</p>
            </div>
            <p style="margin:14px 0 10px;">活动当天，请带上你的礼物准时到场，并登录我们的专属网站进行抽签。命运将决定你的礼物会被送到哪位幸运儿手中！<br>
            当然，你也会收到另一位神秘参与者精心准备的礼物～</p>
            <p style="margin:0 0 10px;">如果想更换礼物，请记得<strong>{html.escape(deadline_hint)}</strong>修改信息，并重新通过审核。<br>
            至于你会收到什么礼物嘛……暂时保密！🤫</p>
            <p style="margin:18px 0 0;">See you on Christmas Day!<br><strong>—— Secret Santas</strong></p>
            """,
        )
        await self.send_email(to_email, subject, text_body, html_body)

    async def send_review_rejected(
        self,
        to_email: str,
        nickname: str,
        reason: str,
        deadline_iso: str,
    ) -> None:
        deadline_str = format_display_time(deadline_iso)
        edit_url = self.settings.frontend_url
        subject = "💌 来自 Secret Santas 的一条小小提醒！"
        text_body = (
            f"Hi {nickname}！\n\n"
            f"感谢你报名参加我们的圣诞礼物交换活动！💗\n"
            f"Secret Santas 的小编们已经认真看过你的礼物啦。不过，为了让每一位参与者都能拥有愉快的礼物交换体验，你的礼物可能还需要做一点小小的调整。\n\n"
            f"来自小编的留言：\n"
            f"{reason}\n\n"
            f"不用担心，这并不意味着你不能参加活动！\n"
            f"你仍然可以在 {deadline_str} 前登录网站，修改礼物信息并重新提交审核。\n\n"
            f"🎁 修改报名信息：{edit_url}\n\n"
            f"温馨提醒：\n"
            f"· 礼物价值不超过100元。\n"
            f"· 尽量选择适合不同同学和老师的礼物。\n"
            f"· 请确保礼物在报名截止前通过审核。\n\n"
            f"礼物不一定要昂贵，最重要的是挑选礼物时的那份心意！\n"
            f"期待你的新创意，也期待在圣诞节见到你！✨\n"
            f"—— Secret Santas\n"
        )
        html_body = self._wrap_html(
            f"""
            <p style="margin:0 0 12px;">Hi <strong>{html.escape(nickname)}</strong>！</p>
            <p style="margin:0 0 14px;">感谢你报名参加我们的圣诞礼物交换活动！💗<br>
            Secret Santas 的小编们已经认真看过你的礼物啦。不过，为了让每一位参与者都能拥有愉快的礼物交换体验，你的礼物可能还需要做一点小小的调整。</p>
            <div style="padding:14px 16px;background:#fff2f2;border-left:4px solid #b42318;border-radius:8px;margin:16px 0;">
              <div style="font-weight:600;color:#8d0e17;margin-bottom:4px;">来自小编的留言</div>
              <div style="white-space:pre-wrap;">{html.escape(reason)}</div>
            </div>
            <p style="margin:14px 0 0;">不用担心，这并不意味着你不能参加活动！<br>
            你仍然可以在 <strong>{html.escape(deadline_str)}</strong> 前登录网站，修改礼物信息并重新提交审核。</p>
            <p style="margin:18px 0;text-align:center;">
              <a href="{html.escape(edit_url)}" style="display:inline-block;padding:10px 24px;background:#9c111b;color:#fff7e6;text-decoration:none;border-radius:999px;font-weight:600;">🎁 修改报名信息</a>
            </p>
            <div style="padding:14px 16px;background:#faf0e4;border-radius:8px;margin:16px 0;font-size:14px;color:#5a3235;">
              <div style="font-weight:600;color:#8d0e17;margin-bottom:6px;">温馨提醒</div>
              <ul style="margin:0;padding-left:18px;">
                <li>礼物价值不超过100元。</li>
                <li>尽量选择适合不同同学和老师的礼物。</li>
                <li>请确保礼物在报名截止前通过审核。</li>
              </ul>
            </div>
            <p style="margin:14px 0 0;">礼物不一定要昂贵，最重要的是挑选礼物时的那份心意！<br>
            期待你的新创意，也期待在圣诞节见到你！✨<br>
            <strong>—— Secret Santas</strong></p>
            """,
        )
        await self.send_email(to_email, subject, text_body, html_body)

    async def send_reveal_notification(
        self,
        to_email: str,
        nickname: str,
        event_location: str = "",
    ) -> None:
        draw_url = self.settings.frontend_url
        loc_line = f"\n📍 活动地点：{event_location}" if event_location else ""
        loc_html = (
            f"<p style='margin:10px 0 0;color:#6e4947;font-size:14px;text-align:center;'>📍 活动地点：{html.escape(event_location)}</p>"
            if event_location
            else ""
        )
        subject = "🎁 It's Time! 圣诞礼物抽签正式开始！"
        text_body = (
            f"Hi {nickname}！\n\n"
            f"激动人心的时刻终于到了！\n"
            f"圣诞礼物交换抽签现已正式开放！🎉\n\n"
            f"你的礼物究竟会送给谁呢？\n"
            f"是熟悉的朋友，还是一位尚未认识的新伙伴？\n"
            f"点击下方链接，开启属于你的圣诞惊喜！\n\n"
            f"🎁 立即抽签：{draw_url}{loc_line}\n\n"
            f"请根据抽签结果，在活动现场找到对应昵称的参与者，并将你的礼物亲手交给对方。\n"
            f"每一份礼物都承载着一份心意，每一次交换都可能是一段新友谊的开始。\n\n"
            f"Good luck & Merry Christmas!\n"
            f"—— Secret Santas\n"
        )
        html_body = self._wrap_html(
            f"""
            <p style="margin:0 0 12px;">Hi <strong>{html.escape(nickname)}</strong>！</p>
            <p style="margin:0 0 14px;">激动人心的时刻终于到了！<br>
            圣诞礼物交换抽签现已正式开放！🎉</p>
            <p style="margin:0 0 16px;">你的礼物究竟会送给谁呢？<br>
            是熟悉的朋友，还是一位尚未认识的新伙伴？<br>
            点击下方链接，开启属于你的圣诞惊喜！</p>
            <p style="margin:22px 0 6px;text-align:center;">
              <a href="{html.escape(draw_url)}" style="display:inline-block;padding:12px 28px;background:linear-gradient(135deg,#9c111b,#c41e29);color:#fff8e8;text-decoration:none;border-radius:999px;font-weight:600;letter-spacing:0.5px;">🎁 立即抽签</a>
            </p>
            {loc_html}
            <p style="margin:18px 0 10px;">请根据抽签结果，在活动现场找到对应昵称的参与者，并将你的礼物亲手交给对方。<br>
            每一份礼物都承载着一份心意，每一次交换都可能是一段新友谊的开始。</p>
            <p style="margin:16px 0 0;">Good luck &amp; Merry Christmas!<br><strong>—— Secret Santas</strong></p>
            """,
        )
        await self.send_email(to_email, subject, text_body, html_body)
