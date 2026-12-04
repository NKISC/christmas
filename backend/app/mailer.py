from __future__ import annotations

import asyncio
import html
import logging
import smtplib
import subprocess
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from .config import Settings, format_display_time

logger = logging.getLogger("christmas.mailer")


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

    def _wrap_html(self, title: str, body_html: str) -> str:
        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"></head>
<body style="margin:0;padding:24px;background-color:#2c0408;font-family:-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif;">
  <div style="max-width:520px;margin:0 auto;background:#fffaf5;border-radius:16px;overflow:hidden;border:1px solid #e7c98f;">
    <div style="background:linear-gradient(135deg,#7a0a12,#a8131d);padding:28px 24px;text-align:center;">
      <div style="color:#f7d271;font-size:28px;font-weight:700;letter-spacing:1px;">Gift Exchange</div>
      <div style="color:#fbe9cf;font-size:14px;margin-top:6px;">{html.escape(title)}</div>
    </div>
    <div style="padding:28px 26px;color:#3b1619;font-size:15px;line-height:1.8;">
      {body_html}
    </div>
    <div style="padding:16px 26px;background:#faf1e6;color:#8c635c;font-size:12px;text-align:center;">
      此邮件由圣诞礼物交换系统自动发送，请勿直接回复。
    </div>
  </div>
</body>
</html>"""

    async def send_otp(self, to_email: str, code: str, purpose: str) -> None:
        action_label = "提交圣诞礼物表单" if purpose == "submit" else "查询礼物状态 / 揭晓结果"
        ttl_minutes = max(1, self.settings.otp_ttl_seconds // 60)
        subject = f"【Gift Exchange】您的验证码：{code}"
        text_body = (
            f"您好！\n\n"
            f"您正在进行「{action_label}」操作，本次邮箱验证码为：\n\n"
            f"    {code}\n\n"
            f"验证码将在 {ttl_minutes} 分钟内有效，请勿泄露给他人。\n"
            f"如非本人操作，请忽略此邮件。\n"
        )
        html_body = self._wrap_html(
            "邮箱验证码",
            f"""
            <p style="margin:0 0 14px;">您好，您正在进行 <strong>{html.escape(action_label)}</strong> 操作：</p>
            <div style="margin:20px 0;padding:18px;background:#fff1e0;border:1px dashed #c88d3a;border-radius:12px;text-align:center;">
              <span style="font-size:32px;font-weight:700;letter-spacing:8px;color:#8d0e17;">{html.escape(code)}</span>
            </div>
            <p style="margin:0;color:#6e4947;font-size:13px;">验证码将在 <strong>{ttl_minutes} 分钟</strong>内有效且仅可使用一次。如非本人操作，请忽略本邮件。</p>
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
    ) -> None:
        reveal_str = format_display_time(reveal_time_iso)
        loc_line = f"\n活动地点：{event_location}" if event_location else ""
        loc_html = (
            f"<p style='margin:6px 0 0;'><strong>活动地点：</strong>{html.escape(event_location)}</p>"
            if event_location
            else ""
        )
        subject = "【Gift Exchange】您的礼物已通过审核！"
        text_body = (
            f"{nickname}，您好！\n\n"
            f"好消息！您提交的圣诞礼物「{short_description}」已经通过管理员审核。\n\n"
            f"揭晓时刻：{reveal_str}{loc_line}\n\n"
            f"届时我们将通过邮件通知您，请前往活动页面验证邮箱查看您的专属配对结果：\n"
            f"{self.settings.frontend_url}\n"
        )
        html_body = self._wrap_html(
            "审核通过通知",
            f"""
            <p style="margin:0 0 12px;"><strong>{html.escape(nickname)}</strong>，您好！</p>
            <p style="margin:0 0 14px;">好消息！您提交的圣诞礼物已经通过管理员审核，正式加入本次礼物交换：</p>
            <div style="padding:14px 16px;background:#faf0e4;border-left:4px solid #a8131d;border-radius:8px;margin:16px 0;">
              <p style="margin:0;"><strong>礼物简述：</strong>{html.escape(short_description)}</p>
              <p style="margin:6px 0 0;"><strong>揭晓时刻：</strong>{html.escape(reveal_str)}</p>
              {loc_html}
            </div>
            <p style="margin:14px 0 0;">揭晓时刻到来后，我们会第一时间发邮件提醒您，届时请回到网站验证邮箱查看配对结果。</p>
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
        subject = "【Gift Exchange】您的礼物审核未通过，请修改后重新提交"
        text_body = (
            f"{nickname}，您好！\n\n"
            f"很抱歉，您提交的圣诞礼物暂未通过审核。\n\n"
            f"未通过原因：\n{reason}\n\n"
            f"您可以调整礼物方案，并在报名截止（{deadline_str}）前使用同一邮箱重新提交表单（新提交将直接覆盖原记录）：\n"
            f"{self.settings.frontend_url}\n"
        )
        html_body = self._wrap_html(
            "审核结果通知",
            f"""
            <p style="margin:0 0 12px;"><strong>{html.escape(nickname)}</strong>，您好！</p>
            <p style="margin:0 0 14px;">很抱歉，您提交的圣诞礼物暂未通过本次审核。</p>
            <div style="padding:14px 16px;background:#fff2f2;border-left:4px solid #b42318;border-radius:8px;margin:16px 0;">
              <div style="font-weight:600;color:#8d0e17;margin-bottom:4px;">未通过原因</div>
              <div style="white-space:pre-wrap;">{html.escape(reason)}</div>
            </div>
            <p style="margin:14px 0 0;">您可以在 <strong>{html.escape(deadline_str)}</strong> 之前，使用同一邮箱前往网站重新提交表单（新提交将覆盖原记录）：</p>
            <p style="margin:16px 0 0;text-align:center;">
              <a href="{html.escape(self.settings.frontend_url)}" style="display:inline-block;padding:10px 24px;background:#9c111b;color:#fff7e6;text-decoration:none;border-radius:999px;font-weight:600;">前往重新提交</a>
            </p>
            """,
        )
        await self.send_email(to_email, subject, text_body, html_body)

    async def send_reveal_notification(
        self,
        to_email: str,
        nickname: str,
        event_location: str,
    ) -> None:
        loc_line = f"\n活动地点：{event_location}" if event_location else ""
        loc_html = (
            f"<p style='margin:10px 0 0;color:#6e4947;font-size:14px;'>活动地点：{html.escape(event_location)}</p>"
            if event_location
            else ""
        )
        subject = "【Gift Exchange】圣诞礼物配对已揭晓！"
        text_body = (
            f"{nickname}，圣诞快乐！\n\n"
            f"期待已久的揭晓时刻已经到来，圣诞礼物配对结果现已开放查询！{loc_line}\n\n"
            f"为了保护隐私，配对详情仅限本人前往网站通过邮箱验证码查看：\n"
            f"{self.settings.frontend_url}\n\n"
            f"快去看看你将把礼物送给谁，以及即将收获谁的心意吧！\n"
        )
        html_body = self._wrap_html(
            "惊喜揭晓时刻",
            f"""
            <p style="margin:0 0 12px;"><strong>{html.escape(nickname)}</strong>，圣诞快乐！</p>
            <p style="margin:0 0 14px;">期待已久的揭晓时刻已到，本次圣诞礼物配对现已正式开放查询！</p>
            <p style="margin:0 0 16px;">请前往活动网站，使用您的邮箱验证码登录查看——<strong>你要把礼物送给谁</strong>，以及<strong>你将收到谁的礼物</strong>。</p>
            {loc_html}
            <p style="margin:22px 0 4px;text-align:center;">
              <a href="{html.escape(self.settings.frontend_url)}" style="display:inline-block;padding:12px 28px;background:linear-gradient(135deg,#9c111b,#c41e29);color:#fff8e8;text-decoration:none;border-radius:999px;font-weight:600;letter-spacing:0.5px;">前往揭晓我的礼物</a>
            </p>
            """,
        )
        await self.send_email(to_email, subject, text_body, html_body)
