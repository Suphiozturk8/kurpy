import time

import pytest

from conftest import run
from kurpy.engine import registry, scheduler as scheduler_module
from kurpy.engine.scheduler import Scheduler, format_span, parse_interval, parse_schedule
from kurpy.i18n import get_language, set_language


@pytest.fixture
def english():
    previous = get_language()
    set_language('en')
    yield
    set_language(previous)


@pytest.mark.parametrize(
    ('value', 'seconds'),
    [
        (30, 30.0),
        (7.5, 7.5),
        ('45', 45.0),
        ('5m', 300.0),
        ('1.5h', 5400.0),
        ('1d', 86400.0),
        (' 10 S ', 10.0),
    ],
)
def test_parse_interval(value, seconds):
    assert parse_interval(value) == seconds


@pytest.mark.parametrize('value', [True, 4, '4s', 'soon', '', '5 minutes', None])
def test_parse_interval_rejects(value):
    with pytest.raises(ValueError):
        parse_interval(value)


def test_parse_schedule_accepts_intervals_and_cron():
    assert parse_schedule('5m') == (300.0, None)
    assert parse_schedule('daily 09:00') == (0.0, '0 9 * * *')
    assert parse_schedule('0 9 * * 1-5') == (0.0, '0 9 * * 1-5')
    with pytest.raises(ValueError):
        parse_schedule('61 * * * *')
    with pytest.raises(ValueError):
        parse_schedule('whenever')


@pytest.mark.parametrize(
    ('seconds', 'text'),
    [
        (-3, '0 s'),
        (30, '30 s'),
        (60, '1 min'),
        (90, '1 min 30 s'),
        (3000, '50 min'),
        (5400, '1.5 h'),
        (7200, '2 h'),
        (172800, '2 d'),
    ],
)
def test_format_span(english, seconds, text):
    assert format_span(seconds) == text


@pytest.fixture
def jobs(tmp_path, monkeypatch, client):
    path = tmp_path / 'jobs.json'
    monkeypatch.setattr(scheduler_module, 'JOBS_FILE', path)
    instance = Scheduler()
    instance._path = path
    return instance


def test_jobs_are_saved_and_loaded(jobs):
    assert jobs.add('ping', 60, 'print(1)') is False
    assert jobs.add('ping', 120, 'print(2)') is True
    assert jobs.set_enabled('ping', False)
    assert not jobs.set_enabled('missing', False)

    reloaded = Scheduler()
    reloaded._path = jobs._path
    reloaded.load()
    job = reloaded.jobs['ping']
    assert (job.interval, job.code, job.enabled) == (120, 'print(2)', False)
    assert reloaded.remove('ping')
    assert not reloaded.remove('ping')


def test_cron_job_gets_next_run_in_the_future(jobs):
    jobs.add('morning', 0.0, 'pass', cron_text='0 9 * * *')
    assert jobs.jobs['morning'].next_run > time.time()


def test_run_once_returns_output_and_result(jobs):
    jobs.add('calc', 60, 'print("working")\n6 * 7')
    assert run(jobs.run_once(jobs.jobs['calc'])) == 'working\n42'


def test_failures_pause_the_job_and_notify(jobs, client):
    jobs.add('broken', 60, '1 / 0')
    job = jobs.jobs['broken']
    for _ in range(registry.MAX_FAILURES):
        try:
            raise ZeroDivisionError('division by zero')
        except ZeroDivisionError as error:
            run(jobs.record_failure(job, error))
    assert job.enabled is False
    assert job.last_error == 'ZeroDivisionError: division by zero'
    assert len(client.sent) == registry.MAX_FAILURES
    assert all(chat == 'me' for _, chat, _ in client.sent)


def test_a_one_time_job_interrupted_by_shutdown_is_kept(jobs):
    import asyncio

    jobs.add_once('later', time.time(), 'import asyncio; await asyncio.sleep(5)')

    async def scenario():
        task = asyncio.create_task(jobs._execute(jobs.jobs['later']))
        await asyncio.sleep(0.05)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    run(scenario())
    assert 'later' in jobs.jobs


def test_a_finished_one_time_job_is_removed(jobs):
    jobs.add_once('now', time.time(), '1 + 1')
    run(jobs._execute(jobs.jobs['now']))
    assert 'now' not in jobs.jobs
