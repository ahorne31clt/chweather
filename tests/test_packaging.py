import json
from pathlib import Path
import pytest
from scripts import package_site as export


def test_source_export_does_not_require_any_generated_data(tmp_path,monkeypatch):
    monkeypatch.setattr(export,'ROOT',tmp_path)
    files=list(export.site_files(include_generated=False))
    assert tmp_path/'index.html' in files
    assert not any('generated' in p.parts for p in files)
    with pytest.raises(FileNotFoundError,match='Missing generated products: sunset, weather'):
        list(export.site_files())


def test_product_validation_reports_missing_models_and_airports(tmp_path,monkeypatch):
    monkeypatch.setattr(export,'ROOT',tmp_path)
    with pytest.raises(FileNotFoundError,match=r'python -m models'):
        list(export.product_files('models'))
    folder=tmp_path/'generated/models';folder.mkdir(parents=True)
    (folder/'latest.json').write_text('{"models":[]}')
    with pytest.raises(FileNotFoundError,match='airports/latest.json'):
        list(export.product_files('models'))


def test_referenced_overlay_probe_and_nested_json_are_required(tmp_path,monkeypatch):
    monkeypatch.setattr(export,'ROOT',tmp_path)
    folder=tmp_path/'generated/ensembles';folder.mkdir(parents=True)
    (folder/'latest.json').write_text(json.dumps({'images':[{'image_filename':'map.png','overlay_filename':'lines.webp','readout':{'filename':'probe.bin.gz'}}]}))
    for name in ('map.png','lines.webp'):
        (folder/name).write_bytes(b'fixture')
    with pytest.raises(FileNotFoundError,match='probe.bin.gz'):
        list(export.product_files('ensembles'))
    (folder/'probe.bin.gz').write_bytes(b'fixture')
    assert {p.name for p in export.product_files('ensembles')}=={'latest.json','map.png','lines.webp','probe.bin.gz'}
    (folder/'latest.json').write_text('{"image_filename":"../private.png"}')
    with pytest.raises(ValueError,match='Unsafe'):
        list(export.product_files('ensembles'))


def test_sunset_lookup_binary_is_validated_and_cname_is_preserved(tmp_path,monkeypatch):
    monkeypatch.setattr(export,'ROOT',tmp_path)
    folder=tmp_path/'generated/sunset';folder.mkdir(parents=True)
    for name in ('latest.json','lookup.json'):
        (folder/name).write_text('{}')
    (folder/'latest.png').write_bytes(b'fixture')
    with pytest.raises(FileNotFoundError,match='lookup.bin.gz'):
        list(export.product_files('sunset'))
    (tmp_path/'CNAME').write_text('chweather.org\n')
    assert tmp_path/'CNAME' in list(export.static_files())


def test_workflow_generates_every_packaged_product_before_publishing():
    workflow=(Path(__file__).resolve().parents[1]/'.github/workflows/sunset.yml').read_text()
    from scripts.run_product import outlook_products
    assert set(outlook_products())==set(export.PRODUCTS)-{'models','seasonal','optics','sunset'}
    sunset=(Path(__file__).resolve().parents[1]/'.github/workflows/sunset-outlook.yml').read_text()
    for hour in (8,12,16):
        assert f"cron: '0 {hour} * * *'\n      timezone: America/New_York" in sunset
    assert '0 16 * * *' not in workflow
    assert 'name: forecast-sunset' in sunset
    assert '--check --product sunset' in sunset
    assert 'fromJSON(needs.verify.outputs.products)' in workflow
    assert 'needs: verify' in workflow
    assert 'fail-fast: false' in workflow
    assert '--check --product "$PRODUCT"' in workflow
    assert "if: always() && steps.stage.outcome == 'success'" in workflow
    assert 'timezone: America/New_York' in workflow
    assert 'timeout-minutes: 40' in workflow
    assert '--only-binary=:all:' in workflow
    models=(Path(__file__).resolve().parents[1]/'.github/workflows/models.yml').read_text()
    seasonal=(Path(__file__).resolve().parents[1]/'.github/workflows/seasonal.yml').read_text()
    for generator in (workflow, sunset, models, seasonal):
        assert 'apt-get' not in generator
        assert generator.count('Verify ecCodes can decode GRIB') == generator.count('python -m pip install')
    assert 'model: [gfs, hrrr, woofnam, rrfs, ecmwf]' in models
    assert 'python -m models --model "$MODEL"' in models
    publish=(Path(__file__).resolve().parents[1]/'.github/workflows/publish.yml').read_text()
    assert 'Hourly solar optics' in publish
    assert 'Daily weather outlooks, Daily sunset outlook' in publish
    assert 'scripts.collect_publication' in publish
    assert 'workflow_run.conclusion ==' not in publish


def test_large_project_pdfs_stay_in_portable_zip_but_not_pages(tmp_path,monkeypatch):
    from zipfile import ZipFile
    monkeypatch.setattr(export,'ROOT',tmp_path)
    public=tmp_path/'index.html'
    public.write_text('site')
    for name in export.REPOSITORY_DOWNLOADS:
        path=tmp_path/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(b'pdf fixture')
    assert not set(tmp_path/name for name in export.REPOSITORY_DOWNLOADS)&set(export.static_files())
    monkeypatch.setattr(export,'checked_files',lambda:[public])
    output=tmp_path/'portable.zip'
    export.package(output,zipped=True)
    with ZipFile(output) as archive:
        assert set(export.REPOSITORY_DOWNLOADS)<=set(archive.namelist())
