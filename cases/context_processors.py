from django.conf import settings


def wxa_embed(request):
    if not getattr(settings, 'WXO_EMBED_ENABLED', False):
        return {}

    orchestration_id = getattr(settings, 'WXO_EMBED_ORCHESTRATION_ID', '').strip()
    host_url = getattr(settings, 'WXO_EMBED_HOST_URL', '').strip()
    if not orchestration_id or not host_url:
        return {}

    url_name = ''
    try:
        if request.resolver_match:
            url_name = request.resolver_match.url_name or ''
    except Exception:
        url_name = ''

    page_agents = getattr(settings, 'WXO_PAGE_AGENTS', {}) or {}
    page_agent_id = str(page_agents.get(url_name, '')).strip()
    fallback_agent_id = getattr(settings, 'WXO_EMBED_AGENT_ID', '').strip()

    agent_id = page_agent_id or fallback_agent_id
    return {
        'wxa_embed_enabled': True,
        'wxa_agent_id': agent_id,
        'wxa_host_url': host_url,
        'wxa_orchestration_id': orchestration_id,
        'wxa_agent_env_id': getattr(settings, 'WXO_EMBED_AGENT_ENV_ID', '').strip(),
    }
