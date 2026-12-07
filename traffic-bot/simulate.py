"""
Traffic simulator for the TaskFlow analytics practice site.

Each simulated user gets a fresh Chrome profile (= a new GA4 client_id),
a random persona, a random traffic source (UTM tags) and a random device.

Only run this against your own site and your own analytics properties.

Examples:
    python simulate.py                       # 20 users against http://localhost:8000
    python simulate.py --users 100 --headless --workers 3
    python simulate.py --url https://your-site.netlify.app --users 50
"""

import argparse
import random
import string
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlencode

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

# ----------------------------------------------------------------------------
# Weighted choices: edit these to change the shape of your traffic
# ----------------------------------------------------------------------------

PERSONAS = {          # name: weight (%)
    "bouncer": 40,
    "browser": 25,
    "lead": 15,
    "signup": 10,
    "buyer": 10,
}

# (utm params or None for direct, weight). GA4 maps these to default channel groups.
TRAFFIC_SOURCES = [
    (None, 25),                                                                         # Direct
    ({"utm_source": "google", "utm_medium": "organic"}, 20),                            # Organic Search
    ({"utm_source": "google", "utm_medium": "cpc", "utm_campaign": "brand_search"}, 15),  # Paid Search
    ({"utm_source": "linkedin", "utm_medium": "social", "utm_campaign": "launch_post"}, 12),  # Organic Social
    ({"utm_source": "facebook", "utm_medium": "paid_social", "utm_campaign": "retargeting"}, 10),  # Paid Social
    ({"utm_source": "newsletter", "utm_medium": "email", "utm_campaign": "dec_newsletter"}, 10),  # Email
    ({"utm_source": "producthunt.com", "utm_medium": "referral"}, 8),                   # Referral
]

DESKTOP_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
DEVICES = [
    ({"name": "desktop", "size": (1366, 768), "ua": DESKTOP_UA}, 55),
    ({"name": "desktop_large", "size": (1920, 1080), "ua": DESKTOP_UA}, 10),
    ({"name": "mobile_android", "mobile": {"deviceMetrics": {"width": 412, "height": 915, "pixelRatio": 2.6},
      "userAgent": "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/131.0.0.0 Mobile Safari/537.36"}}, 20),
    ({"name": "mobile_iphone", "mobile": {"deviceMetrics": {"width": 390, "height": 844, "pixelRatio": 3},
      "userAgent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
                   "(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"}}, 10),
    ({"name": "tablet", "mobile": {"deviceMetrics": {"width": 820, "height": 1180, "pixelRatio": 2},
      "userAgent": "Mozilla/5.0 (iPad; CPU OS 17_5 like Mac OS X) AppleWebKit/605.1.15 "
                   "(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"}}, 5),
]

LANDING_PAGES = [("index.html", 75), ("pricing.html", 15), ("contact.html", 10)]

FIRST_NAMES = ["Aarav", "Priya", "Rohan", "Sneha", "Arjun", "Isha", "Kabir", "Meera",
               "John", "Emma", "Liam", "Olivia", "Noah", "Ava", "Lucas", "Mia"]
LAST_NAMES = ["Sharma", "Patel", "Iyer", "Khan", "Reddy", "Smith", "Brown", "Garcia", "Lee", "Martin"]
MESSAGES = ["Can I get a demo for my team of 8?", "Do you offer discounts for startups?",
            "How does billing work for the Team plan?", "Is there an API?", "Need help importing tasks."]


def weighted(options):
    """Pick from [(value, weight), ...] or {value: weight}."""
    items = list(options.items()) if isinstance(options, dict) else options
    values, weights = zip(*items)
    return random.choices(values, weights=weights, k=1)[0]


# ----------------------------------------------------------------------------
# A simulated visitor: wraps the browser with human-ish helpers
# ----------------------------------------------------------------------------

class Visitor:
    def __init__(self, base_url, driver, speed):
        self.base = base_url.rstrip("/") + "/"
        self.d = driver
        self.speed = speed
        self.wait = WebDriverWait(driver, 10)
        first, last = random.choice(FIRST_NAMES), random.choice(LAST_NAMES)
        tag = "".join(random.choices(string.ascii_lowercase + string.digits, k=6))
        self.name = f"{first} {last}"
        self.email = f"{first.lower()}.{last.lower()}.{tag}@example.com"
        self.password = "pass" + tag

    def pause(self, lo=1.0, hi=3.0):
        time.sleep(random.uniform(lo, hi) * self.speed)

    def open(self, path, utm=None):
        url = self.base + path
        if utm:
            url += ("&" if "?" in url else "?") + urlencode(utm)
        self.d.get(url)
        self.wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
        self.pause(1, 2)

    def read_page(self, depth=1.0):
        """Scroll down in steps like a person reading (triggers GA4 'scroll' at 90%)."""
        height = self.d.execute_script("return document.body.scrollHeight")
        steps = random.randint(2, 5)
        for i in range(1, steps + 1):
            self.d.execute_script("window.scrollTo(0, arguments[0]);", int(height * depth * i / steps))
            self.pause(0.6, 1.8)

    def click(self, css):
        el = self.wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, css)))
        self.d.execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
        self.pause(0.4, 1.0)
        try:
            el.click()
        except WebDriverException:
            self.d.execute_script("arguments[0].click();", el)  # e.g. covered by the event panel
        self.pause(1, 2)

    def type(self, css, text):
        el = self.wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, css)))
        el.click()
        for ch in text:
            el.send_keys(ch)
            time.sleep(random.uniform(0.03, 0.12) * self.speed)
        self.pause(0.3, 0.8)

    def select(self, css, value=None):
        sel = Select(self.d.find_element(By.CSS_SELECTOR, css))
        if value is None:
            value = random.choice([o.get_attribute("value") for o in sel.options])
        sel.select_by_value(value)
        self.pause(0.3, 0.8)

    def wait_for_page(self, name, timeout=10):
        WebDriverWait(self.d, timeout).until(lambda d: name in d.current_url)
        self.pause(1, 2)

    # -- reusable journeys --
    def sign_up(self):
        self.open("signup.html")
        self.type("#name", self.name)
        self.type("#email", self.email)
        self.type("#password", self.password)
        self.select("#source")
        self.click("#signup-form button[type=submit]")
        self.wait_for_page("thank-you.html")


# ----------------------------------------------------------------------------
# Personas: each returns a short description of what happened
# ----------------------------------------------------------------------------

def bouncer(v, landing, utm):
    # Leaves within 10s on one page, so GA4 counts it as a non-engaged session (bounce)
    v.open(landing, utm)
    if random.random() < 0.5:
        v.d.execute_script("window.scrollBy(0, 300);")
    time.sleep(random.uniform(2, 6))
    return "bounced"


def browser(v, landing, utm):
    v.open(landing, utm)
    v.read_page()
    for page in random.sample(["pricing.html", "contact.html", "index.html", "login.html"], k=random.randint(1, 3)):
        v.open(page)
        v.read_page()
    if random.random() < 0.3:
        v.click("footer a[download]")  # file_download
    if random.random() < 0.15:
        v.click("footer a[target=_blank]")  # outbound click
    return "browsed"


def lead(v, landing, utm):
    v.open(landing, utm)
    v.read_page()
    if landing != "contact.html":
        if random.random() < 0.5 and v.d.find_elements(By.CSS_SELECTOR, "[data-label=home_contact]"):
            v.click("[data-label=home_contact]")
        else:
            v.open("contact.html")
    v.type("#name", v.name)
    if random.random() < 0.25:
        return "abandoned contact form"          # form_start without generate_lead
    v.type("#email", v.email)
    if random.random() < 0.7:            # company is optional
        v.type("#company", random.choice(["Acme Inc", "Globex", "Initech", "Umbrella Corp"]))
    v.select("#topic")
    v.type("#message", random.choice(MESSAGES))
    v.click("#contact-form button[type=submit]")
    v.wait_for_page("thank-you.html")
    return "submitted lead"


def signup(v, landing, utm):
    v.open(landing, utm)
    v.read_page(0.6)
    if v.d.find_elements(By.CSS_SELECTOR, "[data-label=hero_start_free]"):
        v.click("[data-label=hero_start_free]")
    v.sign_up()
    v.click("#ty-link")                  # go to dashboard
    for _ in range(random.randint(1, 4)):
        v.click(random.choice(["[data-column=todo]", "[data-column=doing]", "[data-column=done]"]))
    return "signed up"


def buyer(v, landing, utm):
    v.open(landing, utm)
    v.read_page(0.7)
    if random.random() < 0.6:
        v.sign_up()                      # 60% create an account first (gets a user_id)
    v.open("pricing.html")
    v.read_page()
    if random.random() < 0.15:
        return "left at pricing"         # view_item_list only
    plan = weighted({"starter": 30, "pro": 50, "team": 20})
    v.click(f"[data-plan={plan}]")
    v.wait_for_page("checkout.html")
    if random.random() < 0.3:
        v.click("[data-track=checkout_cancel]")
        return f"abandoned checkout ({plan})"
    email = v.d.find_element(By.CSS_SELECTOR, "#email")
    if not email.get_attribute("value"):
        v.type("#email", v.email)
    v.type("#card", "4242 4242 4242 4242")
    if random.random() < 0.25:
        v.type("#coupon", random.choice(["WELCOME10", "BLACKFRIDAY", "LINKEDIN20"]))
    v.click("#checkout-form button[type=submit]")
    v.wait_for_page("thank-you.html")
    return f"purchased {plan}"


PERSONA_FUNCS = {"bouncer": bouncer, "browser": browser, "lead": lead, "signup": signup, "buyer": buyer}


# ----------------------------------------------------------------------------
# Runner
# ----------------------------------------------------------------------------

def make_driver(device, headless):
    opts = webdriver.ChromeOptions()
    if headless:
        opts.add_argument("--headless=new")
    # Without these, Chrome announces itself as automated/headless and
    # analytics tools may drop the traffic as a bot.
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_argument("--lang=en-US")
    if "mobile" in device:
        opts.add_experimental_option("mobileEmulation", device["mobile"])
    else:
        opts.add_argument(f"--user-agent={device['ua']}")
        opts.add_argument(f"--window-size={device['size'][0]},{device['size'][1]}")
    driver = webdriver.Chrome(options=opts)  # Selenium Manager downloads chromedriver automatically
    driver.set_page_load_timeout(30)
    return driver


def run_user(n, args):
    persona = args.persona or weighted(PERSONAS)
    utm = weighted(TRAFFIC_SOURCES)
    device = weighted(DEVICES)
    landing = weighted(LANDING_PAGES)
    source = f"{utm['utm_source']}/{utm['utm_medium']}" if utm else "direct"
    driver = None
    try:
        driver = make_driver(device, args.headless)
        v = Visitor(args.url, driver, args.speed)
        outcome = PERSONA_FUNCS[persona](v, landing, utm)
        time.sleep(2)                    # let GA4 send its batched events
        driver.get("about:blank")        # page unload flushes anything left
        time.sleep(1)
        ok = True
    except Exception as e:               # keep going if one user fails
        outcome = f"ERROR: {type(e).__name__}: {str(e).splitlines()[0][:100]}"
        ok = False
    finally:
        if driver:
            driver.quit()
    print(f"[{n:>3}] {persona:<8} {device['name']:<15} {source:<26} {landing:<13} -> {outcome}", flush=True)
    return persona, ok


def main():
    p = argparse.ArgumentParser(description="Simulate visitors on the TaskFlow demo site.")
    p.add_argument("--url", default="http://localhost:8000", help="site base URL (default: %(default)s)")
    p.add_argument("--users", type=int, default=20, help="number of visitors to simulate (default: %(default)s)")
    p.add_argument("--workers", type=int, default=1, help="browsers running at the same time (default: %(default)s)")
    p.add_argument("--headless", action="store_true", help="hide the browser windows")
    p.add_argument("--speed", type=float, default=1.0, help="pause multiplier: 0.5 = faster, 2 = slower")
    p.add_argument("--gap", type=float, default=2.0, help="max seconds between starting users (default: %(default)s)")
    p.add_argument("--seed", type=int, help="random seed for repeatable runs")
    p.add_argument("--persona", choices=PERSONA_FUNCS, help="force one persona (useful for testing)")
    args = p.parse_args()
    if args.seed is not None:
        random.seed(args.seed)

    print(f"Simulating {args.users} users on {args.url} with {args.workers} worker(s)\n")
    stats, errors = Counter(), 0
    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = []
            for i in range(1, args.users + 1):
                futures.append(pool.submit(run_user, i, args))
                time.sleep(random.uniform(0, args.gap))
            for f in as_completed(futures):
                persona, ok = f.result()
                stats[persona] += 1
                errors += not ok
    except KeyboardInterrupt:
        print("\nStopped by user.")
        sys.exit(1)

    print("\nDone.", ", ".join(f"{k}: {v}" for k, v in stats.most_common()), f"| errors: {errors}")
    print("Check GA4 > Reports > Realtime now; standard reports fill in within 24-48 hours.")


if __name__ == "__main__":
    main()
