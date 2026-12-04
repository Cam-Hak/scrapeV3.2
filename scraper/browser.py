import re
import sys
import time
from html import escape

from seleniumbase import sb_cdp

from . import config
from .config import REQUEST_DELAY

TURNSTILE = '[name="cf-turnstile-response"]'
CHALLENGE = "cdn-cgi/challenge-platform"
# a form with a Turnstile box carries the marker too, on a page that has already loaded,
# so only Cloudflare's own interstitial counts as a challenge
INTERSTITIAL = re.compile(r"<title[^>]*>\s*(just a moment|attention required)", re.I)
NOSCRIPT = re.compile(r"<noscript\b.*?</noscript>", re.I | re.S)
BASE = re.compile(r"<base\b[^>]*\bhref", re.I)
HEAD = re.compile(r"<head\b[^>]*>", re.I)
SETTLE = 2
CHALLENGE_WAIT = 30
POLL = 0.3
STABLE_READS = 3
PATIENT_READS = 30
SETTLE_POLLS = 40
PATIENT_POLLS = 100
SIZE = "document.documentElement.outerHTML.length"
# headless never clears Cloudflare, so run headed and park the window off-screen
OFFSCREEN = (["--window-position=-3000,-3000", "--window-size=1400,1000"]
             if sys.platform == "win32" else None)


def challenged(html):
    return CHALLENGE in html and INTERSTITIAL.search(html) is not None


def settled(size, sleep, stable=STABLE_READS, polls=SETTLE_POLLS):
    # js-built listings land after the page loads, so poll until the size holds still
    last = size()
    seen = 0
    for _ in range(polls):
        sleep(POLL)
        now = size()
        seen = seen + 1 if now == last else 0
        last = now
        if seen >= stable:
            return


def wait_for(last, now, delay):
    return max(0.0, delay - (now - last)) if last else 0.0


class Browser:
    def __init__(self, headless=None, user_data_dir=None):
        self.headless = config.headless() if headless is None else headless
        # Chrome writes a fresh profile per launch and can leave a GB behind. When
        # the caller owns the directory it can delete it even if we are killed.
        self.user_data_dir = user_data_dir
        self.sb = None
        self.last = None

    def get(self, url, patient=False):
        try:
            return self._fetch(url, patient)
        except Exception:
            pass  # one bad page is not a dead session, so spend a retry before judging
        try:
            return self._fetch(url, patient)
        except Exception:
            self.close()  # a dead session would poison every later fetch
            raise

    def _fetch(self, url, patient=False):
        pause = wait_for(self.last, time.time(), REQUEST_DELAY)
        if pause:
            time.sleep(pause)
        self.last = time.time()
        if self.sb is None:
            # OFFSCREEN is None off Windows, and browser_args=None is what this
            # passed before -- keep that when there is nothing to add
            args = list(OFFSCREEN or [])
            if self.user_data_dir:
                args.append("--user-data-dir=%s" % self.user_data_dir)
            self.sb = sb_cdp.Chrome(url, headless=self.headless,
                                    browser_args=args or None)
        else:
            self.sb.open(url)
        self._settle(patient)
        if self._past_challenge():
            self._settle(patient)  # the interstitial settled, the real page has not
        # scripts always run here, so noscript is never shown; a broken one can swallow the page
        html = NOSCRIPT.sub("", self.sb.get_html())
        if BASE.search(html):
            return html
        # a redirected page's relative links are relative to where it landed, not the address asked for
        base = '<base href="%s">' % escape(self.sb.get_current_url())
        return HEAD.sub(lambda m: m.group(0) + base, html, count=1)

    def _settle(self, patient=False):
        # a quiet run only proves the page finished if it outlasts the page's own pauses
        reads, polls = ((PATIENT_READS, PATIENT_POLLS) if patient
                        else (STABLE_READS, SETTLE_POLLS))
        settled(lambda: self.sb.evaluate(SIZE), self.sb.sleep, reads, polls)

    def _past_challenge(self):
        # a Cloudflare interstitial can outlast the settle poll, so wait for the real page
        html = self.sb.get_html()
        if not challenged(html):
            return False
        deadline = time.time() + CHALLENGE_WAIT
        while challenged(html) and time.time() < deadline:
            if self.sb.is_element_visible(TURNSTILE):
                self.sb.solve_captcha()
            self.sb.sleep(SETTLE)
            html = self.sb.get_html()
        return not challenged(html)

    def close(self):
        if self.sb:
            try:
                self.sb.quit()
            except Exception:
                pass
            self.sb = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
