# TaskFlow — Analytics Practice Website

A simple fake SaaS site for learning GA4, Google Tag Manager and Microsoft Clarity.
Plain HTML/CSS/JS with no build step. Accounts are stored in your browser's localStorage only.

## Pages

| Page | What it's for |
|---|---|
| `index.html` | Landing page with CTA buttons |
| `signup.html` / `login.html` | Account creation and login (demo: `demo@example.com` / `demo123`) |
| `dashboard.html` | Logged-in area (redirects to login if logged out) |
| `pricing.html` → `checkout.html` | Ecommerce funnel with a fake payment |
| `contact.html` | Lead form, plus a slot for an embedded Google Form |
| `thank-you.html` | Confirmation page for signup, lead and purchase |

## 1. Run it locally

```bash
cd analytics-demo-website
python -m http.server 8000      # or: npx serve
```
Open http://localhost:8000. Use a local server rather than double-clicking the file.

## 2. Connect your analytics

Edit the `ANALYTICS_CONFIG` block at the top of **`js/analytics.js`**:

- **GA4**: create a property → Admin → Data streams → Web → copy the `G-XXXX` ID into `GA4_ID`.
- **GTM** (optional, instead of GA4_ID): paste `GTM-XXXX` into `GTM_ID`, then build tags in GTM using
  *Custom Event* triggers named after the events below. Ecommerce events are pushed in the `ecommerce` object.
- **Clarity** (optional): paste the project ID into `CLARITY_ID`.
- **Google Form** (optional): paste the form's embed URL into `GOOGLE_FORM_EMBED_URL`.

Use **either** GA4_ID **or** GTM_ID. If you use both, every event is counted twice.

The dark **📊 Events** button in the bottom-right corner lists every event as it fires, even before any IDs are set.
Set `SHOW_EVENT_PANEL: false` to hide it.

## 3. Check that it works

1. GA4 → Admin → **DebugView**: events appear within seconds (`DEBUG_MODE: true` is set).
2. GA4 → Reports → **Realtime**: you should see your own visit.
3. GA4 → Admin → Events → mark **sign_up**, **generate_lead** and **purchase** as *key events* (conversions).
4. Standard reports take 24–48 hours to fill in.

## Events tracked

| Event | Fires when | Parameters |
|---|---|---|
| `page_view`, `scroll`, `click` (outbound), `file_download` | Automatic (GA4 Enhanced Measurement) | — |
| `cta_click` | Any button marked `data-track="cta_click"` | `label` |
| `form_start` | First click into the signup/contact form | `form_name` |
| `sign_up` | Account created | `method`, `source` |
| `login` / `login_failed` / `logout` | Auth actions | `method` |
| `generate_lead` | Contact form submitted | `form_name`, `topic`, `value` |
| `view_item_list` | Pricing page viewed | `items` |
| `add_to_cart` | "Choose plan" clicked | `value`, `items` |
| `begin_checkout` | Checkout page opened | `value`, `items` |
| `purchase` | "Pay now" clicked | `transaction_id`, `value`, `coupon`, `items` |
| `checkout_cancel` | Cancel link on checkout | — |
| `task_created` / `task_completed` | Dashboard buttons | `column` |

After login and signup, a **user_id** and a **plan** user property are sent, so you can practise User-ID reports.

### Add your own event
Add `data-track` to any element. Its other `data-*` attributes become event parameters:
```html
<button data-track="video_play" data-video="intro">Play</button>
```
Or call it from JavaScript: `track('my_event', { foo: 'bar' })`.

## 4. Put it online (optional, free)

Drag the folder onto **https://app.netlify.com/drop**, or push it to GitHub and turn on **GitHub Pages**.
Then add the live URL to your GA4 data stream.

## 5. Generate traffic with the Selenium bot

`traffic-bot/simulate.py` opens Chrome and behaves like real visitors. Each user gets a fresh browser profile,
so GA4 sees a new visitor. Each user also gets a random **persona**, **traffic source** (UTM tags), **device** and **landing page**.

```bash
pip install -r traffic-bot/requirements.txt
python -m http.server 8000                                  # terminal 1: run the site
python traffic-bot/simulate.py --users 20                   # terminal 2: watch it in Chrome
python traffic-bot/simulate.py --users 100 --headless --workers 3
python traffic-bot/simulate.py --persona buyer --users 5    # test one journey
python traffic-bot/simulate.py --url https://your-site.netlify.app --users 50
```

| Persona | Share | What it does |
|---|---|---|
| bouncer | 40% | Lands, leaves within 10 seconds (counts as a bounce) |
| browser | 25% | Reads 2–4 pages, sometimes downloads the brochure or clicks the outbound link |
| lead | 15% | Fills the contact form (25% give up halfway, which shows form abandonment) |
| signup | 10% | Signs up, then adds or completes tasks in the dashboard |
| buyer | 10% | Often signs up, picks a plan, then sometimes abandons at pricing or checkout, otherwise buys |

Change the weights in the `PERSONAS`, `TRAFFIC_SOURCES`, `DEVICES` and `LANDING_PAGES` lists at the top of the script.
Other options: `--speed 0.5` (faster), `--gap` (seconds between users), `--seed` (repeatable runs).

Tips:
- Set `DEBUG_MODE: false` in `js/analytics.js` before big runs, or DebugView gets flooded.
- GA4 can't backdate data. To get trends over a week, run the script once a day, e.g. with Windows Task Scheduler.
- All visits come from your IP, so location reports will show one city.
- Use this only against your own site and analytics accounts.

## Good things to practise
- Build a funnel exploration: `view_item_list → add_to_cart → begin_checkout → purchase`.
- Compare signup `source` values using a custom dimension (Admin → Custom definitions → register `source`).
- Visit with UTM links, e.g. `index.html?utm_source=linkedin&utm_medium=social&utm_campaign=test`, then check Traffic acquisition.
- Notice that refreshing the thank-you page doesn't create duplicate purchases, because `purchase` fires on the button click.
