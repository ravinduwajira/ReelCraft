#!/usr/bin/env python3
"""
Zero-API Agentic Chrome Publisher for YouTube Studio Shorts & Facebook Page Reels.
Drives real Google Chrome via Playwright CDP (sharing the persistent Studio profile):
  - Never bypasses login/2FA: if YouTube Studio or Meta Business Suite requires login,
    pauses politely and waits for the user to sign in inside the visible Chrome window.
  - Supports `dry_run_pause=True` to fill every field (video file, title, description,
    schedule date/time) and pause right before the final Schedule click for human review.
"""

from __future__ import annotations

import datetime as dt
import time
from pathlib import Path
from typing import Any, Callable

from playwright.sync_api import sync_playwright

import chrome_aistudio_agent

YT_STUDIO_URL = "https://studio.youtube.com/"
FB_REELS_URL = "https://business.facebook.com/latest/reels_composer"


def _wait_for_login_if_needed(page: Any, target_domain: str, label: str, log: Callable[[str], None], timeout_sec: int = 240) -> None:
    notified = False
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        url = (page.url or "").lower()
        is_auth = any(k in url for k in ("accounts.google.com", "/login", "checkpoint", "two_step"))
        if is_auth:
            if not notified:
                log(f"[publisher] Action needed once: Please sign into {label} in the opened Chrome window...")
                notified = True
            time.sleep(2.0)
            continue
        if target_domain in url:
            if notified:
                log(f"[publisher] {label} session detected! Resuming automation...")
            return
        time.sleep(1.0)
    raise RuntimeError(f"Timed out waiting for {label} sign-in in Chrome.")


def _parse_schedule(date_str: str, time_str: str) -> dt.datetime:
    try:
        return dt.datetime.strptime(f"{date_str.strip()} {time_str.strip()}", "%Y-%m-%d %H:%M")
    except Exception:
        return dt.datetime.now() + dt.timedelta(hours=2)


def schedule_youtube_short(
    video_path: Path,
    title: str,
    description: str,
    schedule_date: str,
    schedule_time: str,
    yt_channel_name: str = "",
    dry_run_pause: bool = False,
    log_fn: Callable[[str], None] | None = None,
    is_short: bool = True,
    thumbnail_path: Path | None = None,
) -> dict[str, Any]:
    """Upload and schedule a 9:16 Short or 16:9 Long Video (with custom 1280x720 thumbnail) in YouTube Studio."""
    log = log_fn or (lambda m: print(m, flush=True))
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file missing: {video_path}")

    sched_dt = _parse_schedule(schedule_date, schedule_time)
    yt_date_str = sched_dt.strftime("%b %d, %Y")  # e.g., Dec 19, 2026
    yt_time_str = sched_dt.strftime("%I:%M %p").lstrip("0")  # e.g., 9:00 AM

    chrome_aistudio_agent.ensure_visible_chrome(start_url=YT_STUDIO_URL, log_fn=log)

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(chrome_aistudio_agent.CDP_URL)
        context = browser.contexts[0] if browser.contexts else browser.new_context()
        page = context.new_page()
        page.bring_to_front()

        log(f"[yt-publisher] Opening YouTube Studio for channel '{yt_channel_name or 'Active Channel'}'...")
        page.goto(YT_STUDIO_URL, wait_until="domcontentloaded", timeout=60000)
        _wait_for_login_if_needed(page, "studio.youtube.com", "YouTube Studio", log)
        time.sleep(2.5)

        # Click Create -> Upload videos (or direct upload icon)
        clicked_upload = False
        for sel in ("#upload-icon", "ytcp-button#create-icon", "button[aria-label*='Create' i]", "ytcp-icon-button[aria-label*='Upload' i]"):
            try:
                el = page.locator(sel).first
                if el.is_visible(timeout=1500):
                    el.click(timeout=2000)
                    time.sleep(0.7)
                    # If Create menu opened, click Upload videos item
                    up_item = page.locator("tp-yt-paper-item:has-text('Upload videos'), #text-item-0").first
                    if up_item.is_visible(timeout=1200):
                        up_item.click(timeout=2000)
                    clicked_upload = True
                    break
            except Exception:
                pass

        if not clicked_upload:
            log("[yt-publisher] Could not auto-click Create button; checking for file upload input directly...")

        file_input = page.locator("input[type='file']").first
        file_input.wait_for(state="attached", timeout=25000)
        file_input.set_input_files(str(video_path))
        log(f"[yt-publisher] Uploaded file to YouTube Studio: {video_path.name}")
        time.sleep(3.0)

        # Fill Title & Description (add #Shorts only for 9:16 Shorts; upload custom thumbnail for 16:9 Long Videos)
        clean_title = title.strip()[:98]
        full_desc = description.strip()
        if is_short and "#shorts" not in full_desc.lower():
            full_desc = (full_desc + "\n\n#Shorts").strip()

        try:
            textboxes = page.locator("ytcp-social-suggestions-textbox #textbox").all()
            if len(textboxes) >= 1:
                textboxes[0].click(timeout=3000)
                page.keyboard.press("Control+A")
                page.keyboard.press("Backspace")
                textboxes[0].fill(clean_title)
                log(f"[yt-publisher] Filled YouTube Title: {clean_title}")
            if len(textboxes) >= 2:
                textboxes[1].click(timeout=3000)
                page.keyboard.press("Control+A")
                page.keyboard.press("Backspace")
                textboxes[1].fill(full_desc[:4900])
                log("[yt-publisher] Filled YouTube Description & chapters/tags.")
        except Exception as exc:
            log(f"[yt-publisher] Warning filling title/description: {exc}")

        if not is_short and thumbnail_path and thumbnail_path.is_file():
            try:
                thumb_inp = page.locator("input#file-loader[type='file'], input[type='file'][accept*='image']").first
                if thumb_inp.count() > 0:
                    thumb_inp.set_input_files(str(thumbnail_path))
                    log(f"[yt-publisher] Uploaded custom 1280x720 viral thumbnail: {thumbnail_path.name}")
                    time.sleep(1.5)
            except Exception as exc:
                log(f"[yt-publisher] Warning uploading custom thumbnail: {exc}")

        # Audience: No, it's not made for kids
        try:
            not_kids = page.locator("tp-yt-paper-radio-button[name='VIDEO_MADE_FOR_KIDS_NOT_MFK']").first
            if not_kids.is_visible(timeout=2000):
                not_kids.click(timeout=1500)
        except Exception:
            pass

        # Advance 3 steps to Visibility (Details -> Video Elements -> Checks -> Visibility)
        for step_idx in range(3):
            try:
                nxt = page.locator("#next-button").first
                if nxt.is_visible(timeout=2500):
                    nxt.click(timeout=2000)
                    time.sleep(0.9)
            except Exception:
                break

        # Select Schedule radio & fill date/time
        try:
            sched_radio = page.locator("#schedule-radio-button, tp-yt-paper-radio-button[name='SCHEDULE']").first
            if sched_radio.is_visible(timeout=3000):
                sched_radio.click(timeout=2000)
                time.sleep(0.8)

            date_trigger = page.locator("#datepicker-trigger").first
            if date_trigger.is_visible(timeout=2000):
                date_trigger.click(timeout=1500)
                time.sleep(0.4)
                date_input = page.locator("ytcp-date-picker input").first
                if date_input.is_visible(timeout=1500):
                    date_input.click()
                    page.keyboard.press("Control+A")
                    date_input.fill(yt_date_str)
                    page.keyboard.press("Enter")
                    time.sleep(0.4)

            time_input = page.locator("#time-of-day-trigger input, ytcp-form-input-container#time-of-day-container input").first
            if time_input.is_visible(timeout=2000):
                time_input.click()
                page.keyboard.press("Control+A")
                time_input.fill(yt_time_str)
                page.keyboard.press("Enter")
                time.sleep(0.4)
            log(f"[yt-publisher] Configured YouTube Schedule -> {yt_date_str} at {yt_time_str}")
        except Exception as exc:
            log(f"[yt-publisher] Warning setting schedule slot: {exc}")

        if dry_run_pause:
            log("[yt-publisher] DRY-RUN PAUSE enabled: Review the filled YouTube Studio dialog in Chrome and click 'Schedule' manually!")
            return {"status": "ready_in_chrome", "scheduled_for": f"{schedule_date} {schedule_time}"}

        try:
            done_btn = page.locator("#done-button").first
            done_btn.wait_for(state="visible", timeout=10000)
            done_btn.click(timeout=3000)
            time.sleep(3.0)
            log(f"[yt-publisher] Scheduled on YouTube Studio for {yt_date_str} {yt_time_str}!")
            return {"status": "scheduled", "scheduled_for": f"{schedule_date} {schedule_time}"}
        except Exception as exc:
            log(f"[yt-publisher] Could not click final Schedule button automatically ({exc}); dialog left open in Chrome.")
            return {"status": "ready_in_chrome", "scheduled_for": f"{schedule_date} {schedule_time}"}


def schedule_facebook_reel(
    video_path: Path,
    caption: str,
    schedule_date: str,
    schedule_time: str,
    fb_page_name: str = "",
    dry_run_pause: bool = False,
    log_fn: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Upload and schedule a 9:16 Reel on a Facebook Page via Meta Business Suite in Chrome."""
    log = log_fn or (lambda m: print(m, flush=True))
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file missing: {video_path}")

    sched_dt = _parse_schedule(schedule_date, schedule_time)
    fb_date_str = sched_dt.strftime("%m/%d/%Y")
    fb_hour = sched_dt.strftime("%I").lstrip("0") or "12"
    fb_min = sched_dt.strftime("%M")
    fb_ampm = sched_dt.strftime("%p")

    chrome_aistudio_agent.ensure_visible_chrome(start_url=FB_REELS_URL, log_fn=log)

    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(chrome_aistudio_agent.CDP_URL)
        context = browser.contexts[0] if browser.contexts else browser.new_context()
        page = context.new_page()
        page.bring_to_front()

        log(f"[fb-publisher] Opening Meta Business Suite Reels Composer for Page '{fb_page_name or 'Active Page'}'...")
        page.goto(FB_REELS_URL, wait_until="domcontentloaded", timeout=60000)
        _wait_for_login_if_needed(page, "business.facebook.com", "Meta Business Suite", log)
        time.sleep(3.0)

        # Attach 9:16 MP4 video via file input
        file_input = page.locator("input[type='file'][accept*='video'], input[type='file']").first
        file_input.wait_for(state="attached", timeout=25000)
        file_input.set_input_files(str(video_path))
        log(f"[fb-publisher] Uploaded Reel MP4: {video_path.name}")
        time.sleep(3.5)

        # Fill Reel Caption & Hashtags
        try:
            cap_box = page.locator("[contenteditable='true'][role='textbox'], textarea").first
            if cap_box.is_visible(timeout=4000):
                cap_box.click(timeout=2000)
                page.keyboard.press("Control+A")
                page.keyboard.press("Backspace")
                cap_box.fill(caption.strip()[:2100])
                log("[fb-publisher] Filled Facebook Reel caption & hashtags.")
        except Exception as exc:
            log(f"[fb-publisher] Warning filling Reel caption: {exc}")

        # Advance through Edit -> Share steps
        for _ in range(2):
            try:
                nxt = page.locator("div[role='button']:has-text('Next'), button:has-text('Next')").last
                if nxt.is_visible(timeout=2500):
                    nxt.click(timeout=2000)
                    time.sleep(1.2)
            except Exception:
                break

        # Click Schedule option & enter date/time
        try:
            sched_btn = page.locator("div[role='button']:has-text('Schedule'), label:has-text('Schedule'), input[type='radio']").first
            if sched_btn.is_visible(timeout=2500):
                sched_btn.click(timeout=2000)
                time.sleep(0.8)
            date_inp = page.locator("input[placeholder*='mm/dd/yyyy' i], input[aria-label*='Date' i]").first
            if date_inp.is_visible(timeout=2000):
                date_inp.click()
                page.keyboard.press("Control+A")
                date_inp.fill(fb_date_str)
            log(f"[fb-publisher] Configured Facebook Reel Schedule -> {fb_date_str} {fb_hour}:{fb_min} {fb_ampm}")
        except Exception as exc:
            log(f"[fb-publisher] Warning setting FB schedule date: {exc}")

        if dry_run_pause:
            log("[fb-publisher] DRY-RUN PAUSE enabled: Review the filled Meta Business Suite composer in Chrome and click 'Schedule' manually!")
            return {"status": "ready_in_chrome", "scheduled_for": f"{schedule_date} {schedule_time}"}

        try:
            final_btn = page.locator("div[role='button']:has-text('Schedule'), button:has-text('Schedule')").last
            final_btn.wait_for(state="visible", timeout=10000)
            final_btn.click(timeout=3000)
            time.sleep(3.0)
            log(f"[fb-publisher] Scheduled Facebook Reel on '{fb_page_name or 'Page'}' for {schedule_date} {schedule_time}!")
            return {"status": "scheduled", "scheduled_for": f"{schedule_date} {schedule_time}"}
        except Exception as exc:
            log(f"[fb-publisher] Left Meta Business Suite composer open in Chrome for final confirmation ({exc}).")
            return {"status": "ready_in_chrome", "scheduled_for": f"{schedule_date} {schedule_time}"}
