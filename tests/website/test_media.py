# SPDX-License-Identifier: AGPL-3.0-or-later
"""Uploaded files on the volume or in a private S3-compatible bucket, and image renditions at MEDIA_URL (#132). The
bucket is moto's stand-in for S3: no network."""

import boto3
import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.test import override_settings
from moto import mock_aws
from wagtail.documents.models import Document
from wagtail.images.models import Image
from wagtail.images.tests.utils import get_test_image_file

pytestmark = pytest.mark.django_db

BUCKET = "keepers-files"


def s3_storages(**options) -> dict:
    return {
        "default": {
            "BACKEND": "open_ams.core.storage.PrivateS3Storage",
            "OPTIONS": {
                "bucket_name": BUCKET,
                "region_name": "us-east-1",
                "default_acl": None,
                "file_overwrite": False,
                "querystring_auth": False,
                **options,
            },
        },
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }


@pytest.fixture
def bucket(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        with override_settings(STORAGES=s3_storages()):
            yield client


@pytest.fixture
def volume(tmp_path):
    with override_settings(MEDIA_ROOT=tmp_path):
        yield tmp_path


def keys(client) -> list[str]:
    return [item["Key"] for item in client.list_objects_v2(Bucket=BUCKET).get("Contents", [])]


# --- renditions at MEDIA_URL, whatever holds them ---


@pytest.mark.parametrize("where", ["volume", "bucket"])
def test_a_rendition_is_served_at_the_install_s_own_address(client, request, where):
    request.getfixturevalue(where)
    image = Image.objects.create(title="Lamp", file=get_test_image_file())
    rendition = image.get_rendition("fill-80x60")
    assert rendition.url.startswith("/media/images/")
    response = client.get(rendition.url)
    assert response.status_code == 200 and response["Content-Type"] == "image/png"
    assert "public" in response["Cache-Control"] and "max-age=86400" in response["Cache-Control"]
    assert b"".join(response.streaming_content).startswith(b"\x89PNG")


@pytest.mark.parametrize(
    "path",
    [
        "/media/original_images/test.png",
        "/media/documents/rota.pdf",
        "/media/images/missing.png",
        "/media/images/notes.txt",
        "/media/images/../documents/rota.png",
        "/media/images//test.png",
    ],
)
def test_nothing_but_renditions_is_answered_at_media_url(client, volume, path):
    (volume / "documents").mkdir()
    (volume / "documents" / "rota.pdf").write_bytes(b"%PDF-1.7")
    (volume / "images").mkdir()
    (volume / "images" / "notes.txt").write_text("private")
    assert client.get(path).status_code == 404


def test_only_reading_is_allowed(client, volume):
    assert client.post("/media/images/test.png").status_code == 405


# --- the bucket ---


def test_files_go_to_the_private_bucket_under_the_prefix(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        with override_settings(STORAGES=s3_storages(location="ams")):
            name = default_storage.save("evidence/a.pdf", ContentFile(b"%PDF-1.7 one"))
            again = default_storage.save("evidence/a.pdf", ContentFile(b"%PDF-1.7 two"))
            assert again != name  # never replaced, as on the volume
            assert keys(client) == sorted([f"ams/{name}", f"ams/{again}"])
            with default_storage.open(name, "rb") as file:
                assert file.read() == b"%PDF-1.7 one"
            assert default_storage.url(name) == f"/media/{name}"
            grants = client.get_object_acl(Bucket=BUCKET, Key=f"ams/{name}")["Grants"]
            assert all("AllUsers" not in str(grant["Grantee"]) for grant in grants)
            default_storage.delete(name)
            assert keys(client) == [f"ams/{again}"]


def test_a_document_is_served_through_wagtail_s_view_from_the_bucket(client, bucket):
    document = Document.objects.create(title="Rota", file=ContentFile(b"%PDF-1.7 rota", name="rota.pdf"))
    assert any(key.startswith("documents/") for key in keys(bucket))
    with override_settings(WEBSITE=True):
        response = client.get(document.url)
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == b"%PDF-1.7 rota"


def test_a_page_linking_a_document_renders_and_the_link_downloads(client, volume):
    """Regression: Wagtail's document URLs were not mounted, so a page whose text linked a document failed to render
    (NoReverseMatch) and documents could not be downloaded."""
    from wagtail.rich_text import RichText

    from open_ams.website.models import ContentPage, HomePage

    document = Document.objects.create(title="Rota", file=ContentFile(b"%PDF-1.7 rota", name="rota.pdf"))
    text = RichText(f'<p>See the <a linktype="document" id="{document.pk}">rota</a>.</p>')
    HomePage.objects.get().add_child(instance=ContentPage(title="Rota", slug="rota", body=[("rich_text", text)]))
    with override_settings(WEBSITE=True):
        page = client.get("/rota/")
        assert page.status_code == 200 and f'href="{document.url}"' in page.content.decode()
        download = client.get(document.url)
        assert download.status_code == 200 and b"".join(download.streaming_content) == b"%PDF-1.7 rota"
    with override_settings(WEBSITE=False):
        assert client.get(document.url).status_code == 404
