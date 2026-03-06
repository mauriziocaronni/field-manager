import logging

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(bind=True)
def process_media_ai(self, media_id):
    """Invoke Media Analyzer Agent for a single InterventionMedia record."""
    from .models import InterventionMedia, AIJobQueue
    from django.conf import settings

    try:
        media = InterventionMedia.objects.using('app').get(pk=media_id)
        job, _ = AIJobQueue.objects.using('app').get_or_create(media=media)
        job.status = 'running'
        job.celery_task_id = self.request.id
        job.save(using='app')

        import anthropic
        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

        prompt_map = {
            'audio': 'Transcribe this audio file and provide the full transcript.',
            'image': 'Describe what you see in this image. Identify any damage, issues, or notable elements. Provide a classification label.',
            'video': 'Describe the content of this video. Extract key findings and transcribe any audio.',
            'document': 'Extract and structure the text content from this document.',
        }
        prompt = prompt_map.get(media.media_type, 'Analyze this file and provide relevant information.')

        message = client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=1024,
            messages=[{'role': 'user', 'content': prompt}],
        )
        result_text = message.content[0].text if message.content else ''

        if media.media_type in ('audio', 'video', 'document'):
            media.ai_transcription = result_text
        else:
            media.ai_description = result_text

        media.sync_status = 'processed'
        media.ai_processed_at = timezone.now()
        media.save(using='app')

        job.status = 'completed'
        job.save(using='app')

        _maybe_generate_intervention_summary(media.site_intervention_id)

        return {'status': 'completed', 'media_id': str(media_id)}

    except Exception as exc:
        try:
            job.status = 'failed'
            job.error_message = str(exc)
            job.save(using='app')
        except Exception:
            pass
        raise self.retry(exc=exc, countdown=60, max_retries=3)


def _maybe_generate_intervention_summary(intervention_id):
    """Generate ai_summary on SiteIntervention when all media is processed."""
    from .models import SiteIntervention, InterventionMedia
    from django.conf import settings

    intervention = SiteIntervention.objects.using('app').get(pk=intervention_id)
    all_media = InterventionMedia.objects.using('app').filter(site_intervention=intervention)

    if all_media.filter(sync_status__in=['pending', 'uploaded']).exists():
        return  # Not all processed yet

    parts = []
    for m in all_media:
        if m.ai_transcription:
            parts.append(f'[{m.media_type.upper()} — {m.original_filename}]\n{m.ai_transcription}')
        if m.ai_description:
            parts.append(f'[{m.media_type.upper()} — {m.original_filename}]\n{m.ai_description}')
        if m.ai_classification:
            parts.append(f'Classification: {m.ai_classification}')

    if not parts:
        return

    import anthropic
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    combined = '\n\n'.join(parts)
    prompt = (
        'You are a field intervention analyst. Based on the following collected media analysis, '
        'generate a structured technical report for the Case Manager. '
        'Include: overall findings, identified issues, recommendations, and outcome assessment.\n\n'
        f'{combined}'
    )
    message = client.messages.create(
        model=settings.ANTHROPIC_MODEL,
        max_tokens=2048,
        messages=[{'role': 'user', 'content': prompt}],
    )
    summary = message.content[0].text if message.content else ''
    intervention.ai_summary = summary
    intervention.save(using='app', update_fields=['ai_summary'])


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def process_media_file(self, media_id: str, process_id: str):
    """
    Run the WXO pipeline for an uploaded media file.

    - Updates MediaProcess.status to 'running' → 'completed' / 'failed'
    - On success, writes ai_full_data, ai_description, ai_transcription,
      ai_classification, ai_processed_at, sync_status='processed' on the media row.
    """
    from cases.models import InterventionMedia, MediaProcess
    from cases.pipeline import run_media_pipeline

    process = MediaProcess.objects.using('app').get(pk=process_id)
    process.status = 'running'
    process.started_at = timezone.now()
    process.celery_task_id = self.request.id or ''
    process.save(using='app')

    try:
        media = InterventionMedia.objects.using('app').get(pk=media_id)
        result = run_media_pipeline(media)

        process.status = 'completed'
        process.completed_at = timezone.now()
        process.pipeline_result = result
        process.save(using='app')

        media.ai_full_data = result.get('output_data')

        extraction = result.get('extraction') or {}
        if isinstance(extraction, dict):
            media.ai_description = (
                extraction.get('description')
                or extraction.get('summary')
                or extraction.get('content', '')[:500]
                or None
            )
            media.ai_transcription = (
                extraction.get('transcription')
                or extraction.get('transcript')
                or extraction.get('text')
                or None
            )

        media.ai_classification = (result.get('file') or {}).get('category') or ''
        media.ai_processed_at = timezone.now()
        media.sync_status = 'processed'
        media.save(using='app')

        logger.info("WXO pipeline completed for media %s", media_id)
        return {'status': 'completed', 'process_id': str(process_id)}

    except Exception as exc:
        logger.exception("WXO pipeline failed for media %s", media_id)
        process.status = 'failed'
        process.completed_at = timezone.now()
        process.error_message = str(exc)
        process.save(using='app')
        raise self.retry(exc=exc)
