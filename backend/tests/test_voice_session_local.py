from __future__ import annotations

import asyncio
import importlib
import json
from pathlib import Path

import pytest


def local_module():
    try:
        return importlib.import_module('app.voice_session.local')
    except ModuleNotFoundError:
        pytest.fail('Local speech adapters have not been implemented')


class Synthesizer:
    def __init__(self):
        self.calls = []

    async def synthesize(self, text):
        self.calls.append(text)
        return b'\x00\x01' * 240


@pytest.mark.asyncio
async def test_local_tts_buffers_token_fragments_into_complete_sentences():
    engine = Synthesizer()
    async with local_module().KokoroRealtimeTTS(engine) as tts:
        await tts.send_text('Estou ')
        await tts.send_text('aqui. ')
        await tts.send_text('Pode falar')
        await tts.finish()
        chunks = []
        while (chunk := await tts.receive_audio()) is not None:
            chunks.append(chunk)
    assert engine.calls == ['Estou aqui.', 'Pode falar']
    assert b''.join(chunks) == b'\x00\x01' * 480


@pytest.mark.asyncio
async def test_local_tts_propagates_synthesis_failure_instead_of_hanging():
    class Broken:
        async def synthesize(self, text):
            raise OSError('model unavailable')
    async with local_module().KokoroRealtimeTTS(Broken()) as tts:
        await tts.send_text('Olá.')
        await tts.finish()
        from app.voice_session.tts import VoiceSynthesisError
        with pytest.raises(VoiceSynthesisError, match='áudio local'):
            await asyncio.wait_for(tts.receive_audio(), timeout=1)


class Recognizer:
    def __init__(self):
        self.finals = 0

    def AcceptWaveform(self, audio):
        return False

    def PartialResult(self):
        return json.dumps({'partial': 'deus quanto é dois mais dois'})

    def FinalResult(self):
        self.finals += 1
        return json.dumps({'text': 'deus quanto é dois mais dois'})


@pytest.mark.asyncio
async def test_local_stt_commits_after_short_silence_without_losing_wake_question():
    rec = Recognizer()
    async with local_module().VoskRealtimeSTT(recognizer=rec, silence_ms=400) as stt:
        await stt.send_audio(b'\x00\x20' * 1600)
        partial = await stt.receive_transcript()
        assert partial.text == 'deus quanto é dois mais dois'
        assert not partial.committed
        for _ in range(4):
            await stt.send_audio(b'\x00\x00' * 1600)
        final = await asyncio.wait_for(stt.receive_transcript(), timeout=1)
        assert final.committed
        assert final.text == partial.text
    assert rec.finals == 1


class SegmentingRecognizer:
    """Kaldi closes a segment on its own at a short pause inside the Creator's sentence."""

    def __init__(self, segments):
        self.segments = list(segments)
        self.pending = ''

    def AcceptWaveform(self, audio):
        if any(audio) and self.segments:
            self.pending = self.segments.pop(0)
            return True
        return False

    def Result(self):
        text, self.pending = self.pending, ''
        return json.dumps({'text': text, 'result': []})

    def PartialResult(self):
        return json.dumps({'partial': ''})

    def FinalResult(self):
        return json.dumps({'text': '', 'result': []})


@pytest.mark.asyncio
async def test_a_breath_inside_the_sentence_does_not_split_it_into_two_turns():
    rec = SegmentingRecognizer(['deus qual é', '<UNK>', 'a previsão do tempo'])
    async with local_module().VoskRealtimeSTT(recognizer=rec, silence_ms=1000) as stt:
        await stt.send_audio(b'\x00\x20' * 1600)           # "deus qual é", then Kaldi ends a segment
        for _ in range(6):                                  # a 0.6 s breath
            await stt.send_audio(b'\x00\x00' * 1600)
        await stt.send_audio(b'\x00\x20' * 1600)           # a noise Kaldi cannot place
        await stt.send_audio(b'\x00\x20' * 1600)           # "a previsão do tempo"
        for _ in range(10):                                 # the Creator stops talking
            await stt.send_audio(b'\x00\x00' * 1600)
        committed = []
        while not stt._transcripts.empty():
            transcript = stt._transcripts.get_nowait()
            if transcript.committed:
                committed.append(transcript.text)
    assert committed == ['deus qual é a previsão do tempo']


@pytest.mark.asyncio
async def test_explicit_commit_does_not_duplicate_final_when_silent():
    rec = Recognizer()
    async with local_module().VoskRealtimeSTT(recognizer=rec) as stt:
        await stt.send_audio(b'\x00\x20' * 1600, commit=True)
        assert (await stt.receive_transcript()).committed
        await stt.send_audio(b'', commit=True)
    assert rec.finals == 1


def test_local_voice_does_not_require_speech_credentials(monkeypatch):
    from app.config import settings
    api = importlib.import_module('app.api.voice_session')
    monkeypatch.setattr(settings, 'deus_voice_session_enabled', True)
    configured = getattr(api, '_voice_configured', lambda: False)
    assert configured()


@pytest.mark.asyncio
async def test_local_voice_never_calls_paid_fallback_when_primary_fails():
    from app.inference.contracts import InferenceRequest, InferenceTimeoutError
    from app.voice_session.inference import stream_response

    class Unavailable:
        name = 'freellmapi'
        async def stream(self, request):
            if False:
                yield ''

    with pytest.raises(InferenceTimeoutError):
        _ = [chunk async for chunk in stream_response(
            InferenceRequest(messages=[{'role': 'user', 'content': 'Olá'}]),
            primary=Unavailable(),
        )]


@pytest.mark.asyncio
async def test_local_tts_cancel_does_not_emit_audio_from_old_turn():
    started = asyncio.Event()
    release = asyncio.Event()
    class Delayed:
        async def synthesize(self, text):
            started.set()
            await release.wait()
            return b'old audio'

    tts = local_module().KokoroRealtimeTTS(Delayed())
    async with tts:
        await tts.send_text('Primeira resposta.')
        await started.wait()
    release.set()
    await asyncio.sleep(0)
    assert tts._audio.empty()


@pytest.mark.asyncio
async def test_local_stt_rejects_incomplete_pcm_sample():
    async with local_module().VoskRealtimeSTT(recognizer=Recognizer()) as stt:
        with pytest.raises(ValueError, match='PCM16'):
            await stt.send_audio(b'\x01')


@pytest.mark.asyncio
async def test_long_local_response_does_not_abort_on_phrase_queue_capacity():
    engine = Synthesizer()
    async with local_module().KokoroRealtimeTTS(engine) as tts:
        for _ in range(70):
            await tts.send_text('Uma frase completa. ')
        await tts.finish()
        chunks = []
        while (chunk := await asyncio.wait_for(tts.receive_audio(), timeout=1)) is not None:
            chunks.append(chunk)
    assert len(engine.calls) == 70
    assert b''.join(chunks) == b'\x00\x01' * 240 * 70


@pytest.mark.asyncio
async def test_cancelled_native_synthesis_waiter_is_discarded_before_inference():
    module = local_module()
    lock = getattr(module, '_TTS_LOCK', None)
    run = getattr(module, '_run_synthesis', None)
    assert lock is not None and run is not None, 'Separate cancellable TTS scheduling is required'
    calls = []
    lock.acquire()
    try:
        task = asyncio.create_task(run(lambda: calls.append('obsolete') or b'audio'))
        await asyncio.sleep(0.02)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    finally:
        lock.release()
    await run(lambda: b'current')
    assert calls == []


@pytest.mark.asyncio
async def test_recognition_does_not_wait_for_obsolete_synthesis():
    module = local_module()
    lock = getattr(module, '_TTS_LOCK', getattr(module, '_CPU_LOCK', None))
    lock.acquire()
    try:
        async with module.VoskRealtimeSTT(recognizer=Recognizer()) as stt:
            await asyncio.wait_for(stt.send_audio(b'\x00\x20' * 1600), timeout=0.5)
    finally:
        lock.release()


@pytest.mark.asyncio
async def test_local_stt_batches_browser_worklet_frames_before_native_recognition():
    rec = Recognizer()
    calls = []
    original = rec.AcceptWaveform
    def accept(audio):
        calls.append(len(audio))
        return original(audio)
    rec.AcceptWaveform = accept
    async with local_module().VoskRealtimeSTT(recognizer=rec) as stt:
        for _ in range(40):
            await stt.send_audio(b'\x00\x20' * 40)
        assert (await stt.receive_transcript()).text.startswith('deus')
    assert calls == [3200]


@pytest.mark.asyncio
async def test_long_idle_does_not_force_an_immediate_empty_commit_on_next_question():
    rec = Recognizer()
    async with local_module().VoskRealtimeSTT(recognizer=rec) as stt:
        for _ in range(310):
            await stt.send_audio(b'\x00\x00' * 1600)
        await stt.send_audio(b'\x00\x20' * 1600)
    assert rec.finals == 0


class WordRecognizer:
    """Finalizes one utterance with word timings, as Vosk does with SetWords(True)."""

    def __init__(self, words, *, grammar=False):
        self.words = words
        self.grammar = grammar

    def AcceptWaveform(self, audio):
        return False

    def PartialResult(self):
        return json.dumps({'partial': ''})

    def FinalResult(self):
        words, self.words = self.words, []
        return json.dumps({
            'result': [{'word': w, 'conf': c, 'start': s, 'end': e} for w, c, s, e in words],
            'text': ' '.join(w for w, *_ in words),
        })


async def committed_text(big_words, wake_words, **kwargs):
    stt = local_module().VoskRealtimeSTT(
        recognizer=WordRecognizer(big_words),
        wake_recognizer=None if wake_words is None else WordRecognizer(wake_words, grammar=True),
        **kwargs,
    )
    async with stt:
        await stt.send_audio(b'\x00\x20' * 1600, commit=True)
        transcript = await asyncio.wait_for(stt.receive_transcript(), timeout=1)
    assert transcript.committed
    return transcript.text


@pytest.mark.asyncio
async def test_wake_spotter_restores_deus_misheard_by_the_large_model():
    text = await committed_text(
        [('seis', 0.59, 0.5, 0.9), ('que', 0.9, 1.0, 1.1), ('horas', 0.9, 1.1, 1.5)],
        [('deus', 0.95, 0.48, 0.92), ('[unk]', 0.9, 1.0, 1.5)],
    )
    assert text == 'deus que horas'


@pytest.mark.asyncio
async def test_wake_spotter_alone_wakes_when_the_large_model_heard_nothing():
    assert await committed_text([], [('deus', 0.92, 0.5, 0.9)]) == 'deus'


@pytest.mark.asyncio
async def test_confident_lookalike_vetoes_the_wake_spotter():
    text = await committed_text([('adeus', 0.93, 0.5, 0.9)], [('deus', 1.0, 0.5, 0.9)])
    assert text == 'adeus'


@pytest.mark.asyncio
async def test_low_confidence_wake_spot_is_ignored():
    text = await committed_text([('seis', 0.5, 0.5, 0.9)], [('deus', 0.6, 0.5, 0.9)])
    assert text == 'seis'


@pytest.mark.asyncio
async def test_missing_wake_model_keeps_large_model_transcript():
    assert await committed_text([('seis', 0.5, 0.5, 0.9)], None) == 'seis'


@pytest.mark.asyncio
async def test_wake_spotter_keeps_command_words_touching_the_hit_edges():
    text = await committed_text(
        [('seis', 0.59, 0.5, 0.9), ('que', 0.9, 0.85, 1.1), ('horas', 0.9, 1.1, 1.5)],
        [('deus', 0.95, 0.48, 0.95)],
    )
    assert text == 'deus que horas'


@pytest.mark.asyncio
async def test_wake_spotter_keeps_command_words_inside_a_broad_hit():
    text = await committed_text(
        [('seis', 0.59, 0.5, 0.9), ('que', 0.9, 0.9, 1.1), ('horas', 0.9, 1.1, 1.5)],
        [('deus', 0.95, 0.45, 1.2)],
    )
    assert text == 'deus que horas'


@pytest.mark.asyncio
async def test_wake_spotter_vetoes_lookalike_overlapping_a_narrow_hit():
    text = await committed_text(
        [('adeus', 0.95, 0.4, 1.0), ('amigo', 0.9, 1.0, 1.4)],
        [('deus', 0.9, 0.75, 0.95)],
    )
    assert text == 'adeus amigo'


@pytest.mark.asyncio
async def test_transcript_debug_log_is_opt_in(monkeypatch):
    module = local_module()
    logged = []

    class Logger:
        def info(self, message, *args):
            logged.append(message.format(*args))

    monkeypatch.setattr(module, 'logger', Logger())
    await committed_text([('seis', 0.5, 0.5, 0.9)], [('deus', 0.9, 0.5, 0.9)])
    assert logged == []
    await committed_text([('seis', 0.5, 0.5, 0.9)], [('deus', 0.9, 0.5, 0.9)], debug_transcripts=True)
    assert logged == ["voice_transcript_debug recognized='seis' wake_hits=1 committed_text='deus'"]


def test_prepare_reinstalls_an_empty_or_incomplete_vosk_directory(tmp_path, monkeypatch):
    import zipfile

    from app.voice_session import prepare

    def fake_download(url, archive):
        with zipfile.ZipFile(archive, 'w') as package:
            package.writestr('packaged/am/final.mdl', 'model')

    import sys
    import types

    class Model:
        def __init__(self, path):
            if not (Path(path) / 'am' / 'final.mdl').read_text() == 'model':
                raise Exception('Failed to create a model')

    monkeypatch.setitem(sys.modules, 'vosk', types.SimpleNamespace(Model=Model, SetLogLevel=lambda level: None))
    monkeypatch.setattr(prepare, 'download', fake_download)
    (tmp_path / 'vosk-wake-pt' / 'am').mkdir(parents=True)
    (tmp_path / 'vosk-wake-pt' / 'am' / 'final.mdl').write_text('truncated')
    prepare.install_vosk(tmp_path, 'https://example.invalid/model.zip', 'packaged', 'vosk-wake-pt')
    assert (tmp_path / 'vosk-wake-pt' / 'am' / 'final.mdl').read_text() == 'model'

    monkeypatch.setattr(prepare, 'download', lambda *_: pytest.fail('installed model re-downloaded'))
    prepare.install_vosk(tmp_path, 'https://example.invalid/model.zip', 'packaged', 'vosk-wake-pt')


def test_broken_wake_model_does_not_stop_the_engine(tmp_path, monkeypatch):
    import sys
    import types

    module = local_module()
    (tmp_path / 'vosk-wake-pt').mkdir()

    class Model:
        def __init__(self, path):
            if path.endswith('vosk-wake-pt'):
                raise Exception('Failed to create a model')

    fake_vosk = types.SimpleNamespace(Model=Model, SetLogLevel=lambda level: None)
    fake_kokoro = types.SimpleNamespace(Kokoro=types.SimpleNamespace(from_session=lambda *a: object()))
    fake_rt = types.SimpleNamespace(
        SessionOptions=lambda: types.SimpleNamespace(),
        InferenceSession=lambda *a, **k: object(),
    )
    monkeypatch.setitem(sys.modules, 'vosk', fake_vosk)
    monkeypatch.setitem(sys.modules, 'kokoro_onnx', fake_kokoro)
    monkeypatch.setitem(sys.modules, 'onnxruntime', fake_rt)
    engine = module.LocalSpeechEngine(str(tmp_path))
    assert engine.wake_vosk is None


def test_google_synthesis_returns_24khz_pcm(monkeypatch):
    import base64
    import io
    import wave

    import httpx

    module = local_module()
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(24000)
        audio.writeframes(b'\x01\x02' * 10)
    sent = {}

    class Reply:
        def __init__(self, data):
            self.data = data

        def raise_for_status(self):
            pass

        def json(self):
            return self.data

    def post(url, json, headers, timeout):
        sent.update(json=json, headers=headers)
        return Reply({'audioContent': base64.b64encode(buffer.getvalue()).decode()})

    monkeypatch.setattr(module, '_google_token', ('', 0.0))
    monkeypatch.setattr(httpx, 'get', lambda *a, **k: Reply({'access_token': 'tok', 'expires_in': 3600}))
    monkeypatch.setattr(httpx, 'post', post)
    assert module.google_synthesize('Olá.') == b'\x01\x02' * 10
    assert sent['headers']['Authorization'] == 'Bearer tok'
    assert sent['json']['voice'] == {'languageCode': 'pt-BR', 'name': 'pt-BR-Chirp3-HD-Charon'}
    assert sent['json']['audioConfig'] == {'audioEncoding': 'LINEAR16', 'sampleRateHertz': 24000}
