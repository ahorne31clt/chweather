from tropical.__main__ import parse_outlook
import pytest


def test_outlook_uses_its_own_issue_time_and_safe_text():
    xml=b'''<rss><channel><pubDate>Fri, 30 Oct 2026 12:00:00 GMT</pubDate><item><title>Atlantic Tropical Weather Outlook</title><pubDate>Fri, 30 Oct 2026 11:18:00 GMT</pubDate><link>https://www.nhc.noaa.gov/gtwo.php?basin=atlc</link><description><![CDATA[Tropical Weather Outlook<br>Official forecast information with sufficient text to validate the bulletin.<script>bad()</script>]]></description></item></channel></rss>'''
    result=parse_outlook(xml)
    assert result['published_at_utc']=='2026-10-30T11:18:00Z'
    assert '\n' in result['text'] and 'bad()' not in result['text']


def test_missing_outlook_is_not_treated_as_no_tropical_activity():
    with pytest.raises(ValueError,match='no tropical outlook'):
        parse_outlook(b'<rss><channel><item><title>Service unavailable</title></item></channel></rss>')


@pytest.mark.parametrize('rss,channel,region,start', [
    ('at', 'NHC Atlantic', 'Atlantic', 'June 1st'),
    ('ep', 'NHC Eastern North Pacific', 'Eastern North Pacific', 'May 15th'),
    ('cp', 'CPHC Central North Pacific', 'Central North Pacific', 'June 1st'),
])
def test_only_explicit_matching_notices_outside_season(rss,channel,region,start):
    from datetime import datetime, timezone
    notice=f'The {region} hurricane season runs from {start} through November 30th.'
    xml=f'<rss><channel><title>{channel}</title><item><title>{notice}</title></item></channel></rss>'.encode()
    winter=datetime(2026,12,1,tzinfo=timezone.utc)
    result=parse_outlook(xml,rss,winter)
    assert result['status']=='off_season' and result['text']==notice
    with pytest.raises(ValueError):
        parse_outlook(xml,rss,datetime(2026,6,1,tzinfo=timezone.utc))
    with pytest.raises(ValueError):
        parse_outlook(xml.replace(channel.encode(),b'Unexpected'),rss,winter)
    with pytest.raises(ValueError):
        parse_outlook(xml.replace(notice.encode(),b'Service unavailable'),rss,winter)
