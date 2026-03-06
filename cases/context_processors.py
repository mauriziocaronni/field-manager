from django.conf import settings


def wxa_embed(request):
    if not getattr(settings, 'WXO_EMBED_ENABLED', False):
        return {}
    try:
        url_name = request.resolver_match.url_name if request.resolver_match else ''
    except Exception:
        url_name = ''
    agent_id = getattr(settings, 'WXO_PAGE_AGENTS', {}).get(url_name, '').strip()
    if not agent_id:
        return {}
    return {
        'wxa_agent_id':        agent_id,
        'wxa_host_url':        settings.WXO_EMBED_HOST_URL,
        'wxa_orchestration_id': settings.WXO_EMBED_ORCHESTRATION_ID,
    }
