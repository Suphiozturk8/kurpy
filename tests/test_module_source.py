import pytest

from kurpy.engine.module_source import candidate_urls, install_name

RAW = 'https://raw.githubusercontent.com'


def test_a_repository_is_looked_up_on_the_default_branch_first():
    assert candidate_urls('me/tool') == [
        f'{RAW}/me/tool/HEAD/tool.py',
        f'{RAW}/me/tool/HEAD/module.py',
    ]


def test_a_tag_or_branch_pins_the_download():
    assert candidate_urls('me/tool@v1.2') == [
        f'{RAW}/me/tool/v1.2/tool.py',
        f'{RAW}/me/tool/v1.2/module.py',
    ]
    assert candidate_urls('me/tool@main/sub/x.py') == [f'{RAW}/me/tool/main/sub/x.py']


def test_a_blob_address_becomes_a_raw_address():
    assert candidate_urls('https://github.com/me/tool/blob/v1/x.py') == [f'{RAW}/me/tool/v1/x.py']


@pytest.mark.parametrize('source', ['http://example.com/x.py', 'not a repo', 'me/tool@'])
def test_unsafe_or_malformed_sources_are_rejected(source):
    with pytest.raises(ValueError):
        candidate_urls(source)


def test_the_name_comes_from_the_header_when_it_is_valid():
    code = '"""\nname: nice\n"""\nvalue = 1\n'
    assert install_name(code, f'{RAW}/me/tool/HEAD/module.py', 'me/tool') == 'nice'


def test_an_invalid_header_name_falls_back_to_the_file_name():
    code = '"""\nname: ../../evil\n"""\nvalue = 1\n'
    assert install_name(code, 'http://127.0.0.1:1/tool.py', 'http://127.0.0.1:1/tool.py') == 'tool'


def test_a_generic_file_name_falls_back_to_the_repository_name():
    assert install_name('value = 1\n', f'{RAW}/me/tool/HEAD/module.py', 'me/tool') == 'tool'
    assert install_name('value = 1\n', f'{RAW}/me/tool/HEAD/other.py', 'me/tool') == 'other'
