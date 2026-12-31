"""Shared static dashboard layout; no tracking scripts or customer data."""
from html import escape
from public_links import ENROLL, RENEWAL_FORM, PHONE

def header():
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lubbock electricity rates | Lubbock Power Broker</title>
<meta name="description" content="Compare advertised fixed-rate electricity plans for Lubbock ZIP codes and get help before your electricity contract renews.">
<style>
*{{box-sizing:border-box}} body{{font:16px/1.55 system-ui,sans-serif;margin:0;background:#f5f7fa;color:#173047}}
main{{max-width:1150px;margin:auto;padding:24px 18px 48px}} h1{{font-size:clamp(1.9rem,4vw,3rem);line-height:1.1;margin:.35em 0}} h2{{margin-top:1.5em}}
.hero{{background:#173047;color:white;padding:clamp(20px,4vw,40px);border-radius:16px}} .brand{{font-weight:700;color:#b4e4d5}}
.hero p{{max-width:760px}} .actions{{display:flex;flex-wrap:wrap;gap:12px;margin:18px 0}}
.btn{{display:inline-block;border:1px solid #1b7863;background:#1b7863;border-radius:8px;color:white;padding:12px 18px;font-weight:700;text-decoration:none}}
.hero .btn{{background:#c0e8d9;color:#173047;border-color:#c0e8d9}} .btn.secondary{{background:transparent;color:inherit;border-color:currentColor}}
a{{color:#146252}} a:focus-visible{{outline:3px solid #e8a329;outline-offset:3px}} .card{{background:white;border:1px solid #d6e0e7;border-radius:12px;padding:20px;margin:18px 0}}
table{{border-collapse:collapse;width:100%;background:white;font-variant-numeric:tabular-nums;white-space:nowrap}} td,th{{padding:.65rem;border:1px solid #ccd5dc;text-align:left}} th{{background:#edf3f8}}
tbody tr:nth-child(even){{background:#f4f8fa}} .scroll{{overflow:auto;border-radius:8px}} .note{{color:#42576a;font-size:.92rem}} footer{{margin-top:24px}}
</style></head><body><main>
<header class="hero"><div class="brand">Lubbock Power Broker</div><h1>Lubbock electricity rates</h1>
<p>Compare advertised fixed-rate offers by ZIP code and monthly usage. Not ready to switch? Get help planning your next renewal.</p>
<div class="actions"><a class="btn" href="{escape(ENROLL, quote=True)}">Compare plans for your address</a><a class="btn secondary" href="{escape(RENEWAL_FORM or '#renewal', quote=True)}">Request a free renewal reminder</a><a class="btn secondary" href="sms:+18063195429">Text or Call Shaun: {PHONE}</a><a class="btn secondary" href="tel:+18063195429">Call instead</a></div>
<p>No direct broker fee to you. Shaun Morgan, Texas electricity broker BR250117.</p></header>'''

def footer():
    if RENEWAL_FORM:
        action = f'<a class="btn" href="{escape(RENEWAL_FORM, quote=True)}">Sign up for a free renewal reminder</a>'
        instruction = 'Enter your email, ZIP code and contract end date if known. Your submission is not an enrollment or authorization to switch.'
    else:
        action = f'<a class="btn" href="sms:+18063195429">Text or Call Shaun: {PHONE}</a><a class="btn secondary" href="tel:+18063195429">Call instead</a>'
        instruction = 'Text or call Shaun to request a reminder for your contract renewal. You do not need to switch today.'
    return f'''<section id="renewal" class="card"><h2>Don't miss your next electricity renewal</h2>
<p>{instruction} Review your current contract and any early termination fee before changing plans.</p>
<div class="actions">{action}<a class="btn secondary" href="{escape(ENROLL, quote=True)}">Compare available plans</a></div>
<p class="note">No obligation. Reminder requests are used to follow up about your renewal; you can ask us to stop at any time.</p></section>
<footer class="note"><p>Shaun Morgan · Lubbock Power Broker · BR250117 · Text or Call Shaun: <a href="sms:+18063195429">{PHONE}</a> · <a href="tel:+18063195429">Call instead</a></p>
<p>Independent broker, not your electric utility. Participating providers fund commissions paid through EnergyEgo; no direct broker fee. Offers may not include every available plan, and rates, eligibility and delivery charges may change. Verify your address, usage, Electricity Facts Label and contract terms before enrolling. Savings are not guaranteed.</p></footer></main></body></html>'''
