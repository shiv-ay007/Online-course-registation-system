from urllib.parse import parse_qs, urlparse

from django import template
from django.conf import settings
from django.template.defaultfilters import slugify

register = template.Library()


@register.filter
def asset_url(value):
    if not value:
        return ""

    name = getattr(value, "name", None) or str(value)
    if not name:
        return ""
    if name.startswith(("http://", "https://", "/")):
        return name
    if name.startswith("static/"):
        return f"/{name}"
    if name.startswith("media/"):
        return f"/{name}"
    return f"{settings.MEDIA_URL}{name}"


@register.filter
def youtube_embed(value):
    if not value:
        return ""
    parsed = urlparse(value)
    host = parsed.netloc.lower()
    if "youtu.be" in host:
        video_id = parsed.path.strip("/")
        return f"https://www.youtube.com/embed/{video_id}"
    if "youtube.com" in host:
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
            return f"https://www.youtube.com/embed/{video_id}" if video_id else value
        if parsed.path.startswith("/embed/"):
            return value
    return value


@register.filter
def in_list(value, values):
    return value in values


@register.filter
def currency(value):
    try:
        return f"{float(value):,.0f}"
    except (TypeError, ValueError):
        return value


@register.filter
def money(value):
    try:
        amount = float(value)
        symbol = getattr(settings, "SITE_CURRENCY_SYMBOL", "$")
        return f"{symbol}{amount:,.2f}"
    except (TypeError, ValueError):
        return value


@register.filter
def slugify_name(value):
    return slugify(value)
