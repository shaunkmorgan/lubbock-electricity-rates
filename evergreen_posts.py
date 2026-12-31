"""Pure validation and scheduling of owner-approved evergreen content."""
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from market_posts import TZ, scheduled_time
from public_links import ENROLL, RENEWAL_FORM, with_broker_footer, without_broker_footer

HORIZON = timedelta(days=35)
LOOKBACK = timedelta(days=45)
LEAD = timedelta(minutes=20)
MAX_PER_WEEK = 2
MAX_PER_RUN = 12
SLOT_HOUR = 11
MARKER_RE = re.compile(r'(?<!\w)#LPBE(\d{8})(?!\w)')

@dataclass(frozen=True)
class Draft:
    day: date
    category: str
    caption: str
    headline: str = ''
    theme: str = 'education'

    @property
    def marker(self):
        return f'#LPBE{self.day:%Y%m%d}'

    @property
    def message(self):
        return with_broker_footer(self.caption) + '\n\n' + self.marker


def load_batches(directory: Path):
    """Only explicit boolean approval enables a batch. Never read markdown drafts."""
    approved, pending, seen_days, captions = [], [], set(), set()
    for path in sorted(directory.glob('*.json')):
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or set(data) != {'month', 'approved', 'posts'}:
            raise ValueError(f'Invalid batch structure: {path.name}')
        if type(data['approved']) is not bool or not isinstance(data['posts'], list):
            raise ValueError(f'Invalid approval or posts: {path.name}')
        if not re.fullmatch(r'\d{4}-\d{2}', data['month']) or path.stem != data['month']:
            raise ValueError(f'Invalid month: {path.name}')
        for raw in data['posts']:
            if not isinstance(raw, dict) or set(raw) != {'date', 'category', 'caption', 'headline', 'theme'}:
                raise ValueError('Invalid evergreen post structure')
            day = date.fromisoformat(raw['date'])
            if day.isoformat()[:7] != data['month'] or day in seen_days:
                raise ValueError('Duplicate or out-of-month evergreen date')
            cat = raw['category']
            if (day.weekday(), cat) not in ((0, 'education'), (2, 'renewal'), (2, 'savings')):
                raise ValueError('Use Monday education or Wednesday renewal/savings')
            headline = raw['headline']
            theme = raw['theme']
            if not isinstance(headline, str) or not 8 <= len(headline.strip()) <= 105 or '\n' in headline or 'http' in headline.lower():
                raise ValueError('Invalid graphic headline')
            if theme not in ('education','renewal','savings','moving') or (cat == 'renewal' and theme != 'renewal'):
                raise ValueError('Invalid graphic theme')
            caption = raw['caption']
            if not isinstance(caption, str) or not 20 <= len(caption.strip()) <= 1800:
                raise ValueError('Invalid caption length')
            caption = caption.strip()
            if re.search(r'#LPB', caption, re.I):
                raise ValueError('Reserved publisher marker in caption')
            urls = {url.rstrip('.,)') for url in re.findall(r'https?://[^\s<>]+', caption)}
            if ENROLL not in urls or (cat == 'renewal' and (not RENEWAL_FORM or RENEWAL_FORM not in urls)):
                raise ValueError('Missing personalized enrollment or direct renewal link')
            for url in urls:
                host = (urlsplit(url).hostname or '').lower()
                if host in ('energyego.co','www.energyego.co','energyego.com','www.energyego.com') and url != ENROLL:
                    raise ValueError('Non-personalized EnergyEgo link')
            normalized = ' '.join(without_broker_footer(caption).casefold().split())
            if data['approved'] and normalized in captions:
                raise ValueError('Duplicate approved evergreen caption')
            if data['approved']:
                captions.add(normalized)
            seen_days.add(day)
            (approved if data['approved'] else pending).append(Draft(day, cat, caption, headline.strip(), theme))
    return sorted(approved, key=lambda p:p.day), sorted(pending, key=lambda p:p.day)


def slot_for(draft, now):
    """Nominal 11am Central; recover until 8pm the following Tue/Thu."""
    slot = datetime.combine(draft.day, time(SLOT_HOUR), TZ)
    if slot > now + HORIZON:
        return None, 'outside_horizon'
    earliest = now + LEAD
    if slot >= earliest:
        return slot, 'nominal'
    last_day = draft.day + timedelta(days=1)
    if earliest.date() > last_day:
        return None, 'expired'
    target = max(earliest, datetime.combine(earliest.date(), time(SLOT_HOUR), TZ))
    # Round up to the next 15-minute boundary.
    target = target.replace(second=0, microsecond=0) + timedelta(minutes=(-target.minute) % 15)
    if target < earliest:
        target += timedelta(minutes=15)
    if target.hour >= 20:
        target = datetime.combine(target.date()+timedelta(days=1), time(SLOT_HOUR), TZ)
    if target.date() > last_day:
        return None, 'expired'
    return target, 'recovered'


def existing(posts):
    markers, captions, occupied, weekly = set(), set(), [], {}
    for p in posts:
        message = p.get('message') or ''
        matches = MARKER_RE.findall(message)
        markers.update(matches)
        stripped = without_broker_footer(MARKER_RE.sub('', message).strip())
        if stripped: captions.add(' '.join(stripped.casefold().split()))
        value = p.get('scheduled_publish_time') or p.get('created_time')
        if value:
            stamp = scheduled_time(value)
            if p.get('scheduled_publish_time'): occupied.append(stamp)
        else:
            if matches: raise ValueError('Evergreen post missing timestamp; review Page')
            continue
        if matches:
            key = stamp.isocalendar()[:2]
            weekly[key] = weekly.get(key, 0) + 1
    return markers, captions, occupied, weekly


def plan(drafts, posts, now):
    markers, captions, occupied, weekly = existing(posts)
    planned, skipped = [], []
    for d in drafts:
        slot, reason = slot_for(d, now)
        if d.marker[5:] in markers or ' '.join(without_broker_footer(d.caption).casefold().split()) in captions:
            reason = 'already_covered'
        elif slot is not None:
            week = slot.isocalendar()[:2]
            if weekly.get(week, 0) >= MAX_PER_WEEK: reason = 'weekly_cap'
            elif any(abs(t-slot) < timedelta(minutes=60) for t in occupied): reason = 'slot_conflict'
            elif len(planned) >= MAX_PER_RUN: reason = 'run_cap'
            else:
                planned.append((d,slot,reason))
                occupied.append(slot)
                weekly[week] = weekly.get(week, 0) + 1
                continue
        skipped.append({'date':d.day.isoformat(),'reason':reason})
    return planned, skipped
