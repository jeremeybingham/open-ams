# SPDX-License-Identifier: AGPL-3.0-or-later
"""Page types, menus and the footer (D-0185, D-0186).

Page types: the home page, content pages, section (landing) pages that list their pages, and a news index with its
posts (paginated, with an Atom feed at ``feed/``). Each extends ``website/base.html``. Bodies are built from the
blocks in ``open_ams.website.blocks``; a page holding a video widens its Content Security Policy to the providers'
frames. Menus (main and footer) are snippets; the footer's contact details are a setting. Each page type may have an
image for sharing; what robots.txt says is a setting (#129, ``open_ams.website.seo``). A members-only rule limits a
page and the pages below it to members holding chosen membership types or serving in chosen groups (#130,
``open_ams.website.members_only``). Form pages are Wagtail's form builder with spam checks, a staff email and a
retention period of their own (#131, ``open_ams.website.forms``).
"""

import datetime
from typing import ClassVar

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils.translation import gettext_lazy as _
from modelcluster.fields import ParentalKey
from wagtail.admin.panels import FieldPanel, FieldRowPanel, InlinePanel, MultiFieldPanel
from wagtail.contrib.forms.models import AbstractForm, AbstractFormField, validate_to_address
from wagtail.contrib.routable_page.models import RoutablePageMixin, path
from wagtail.contrib.settings.models import BaseGenericSetting, register_setting
from wagtail.fields import StreamField
from wagtail.models import Page, PageViewRestriction
from wagtail.search import index

from open_ams.history import track
from open_ams.website import embeds
from open_ams.website.blocks import BodyBlock, LinkBlock
from open_ams.website.page_forms import WebsiteFormPageForm, WebsitePageForm

NEWS_PER_PAGE = 10
FEED_ITEMS = 20


class SharePage(Page):
    """A page with an image of its own for sharing (Open Graph and Twitter card, #129). Abstract."""

    share_image = models.ForeignKey(
        "wagtailimages.Image",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("image for sharing"),
        help_text=_(
            "Shown when the page is shared on social media. Without one, the theme's logo is used. Its alt text is "
            "the image's description."
        ),
    )

    promote_panels: ClassVar = [*Page.promote_panels, FieldPanel("share_image")]

    class Meta:
        abstract = True

    def sharing(self) -> tuple | None:
        """The image to share the page with and its alt text, or None for the theme's logo."""
        if self.share_image_id:
            return self.share_image, self.share_image.description
        return None


class BodyPage(SharePage):
    """A page with a body of blocks. Abstract: each page type below is one."""

    body = StreamField(BodyBlock(), blank=True, verbose_name=_("body"))

    base_form_class = WebsitePageForm  # the heading-order check (#134)
    search_fields: ClassVar = [*Page.search_fields, index.SearchField("body")]

    class Meta:
        abstract = True

    def has_video(self) -> bool:
        return any(block.block_type == "video" for block in self.body)

    def serve(self, request, *args, **kwargs):
        response = super().serve(request, *args, **kwargs)
        if self.has_video():
            response._csp_config = embeds.csp_with_frames()
        return response


class HomePage(BodyPage):
    """The site's root page: one per site, directly under Wagtail's root."""

    parent_page_types: ClassVar[list[str]] = ["wagtailcore.Page"]
    subpage_types: ClassVar[list[str]] = [
        "website.ContentPage",
        "website.SectionPage",
        "website.NewsIndexPage",
        "website.FormPage",
        "website.DirectoryPage",
    ]
    max_count_per_parent = 1
    template = "website/home_page.html"

    content_panels: ClassVar = [*Page.content_panels, FieldPanel("body")]

    class Meta:
        verbose_name = _("home page")
        verbose_name_plural = _("home pages")


class SectionPage(BodyPage):
    """A landing page for a part of the site: an introduction, a body, then a list of its pages."""

    intro = models.TextField(_("introduction"), blank=True, max_length=500)

    parent_page_types: ClassVar[list[str]] = ["website.HomePage", "website.SectionPage"]
    subpage_types: ClassVar[list[str]] = [
        "website.ContentPage",
        "website.SectionPage",
        "website.NewsIndexPage",
        "website.FormPage",
        "website.DirectoryPage",
    ]
    template = "website/section_page.html"

    content_panels: ClassVar = [*Page.content_panels, FieldPanel("intro"), FieldPanel("body")]
    search_fields: ClassVar = [*BodyPage.search_fields, index.SearchField("intro")]

    class Meta:
        verbose_name = _("section page")
        verbose_name_plural = _("section pages")

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        context["children"] = self.get_children().live().public().specific()
        return context


class ContentPage(BodyPage):
    """An ordinary page of text, images and other blocks."""

    parent_page_types: ClassVar[list[str]] = ["website.HomePage", "website.SectionPage", "website.ContentPage"]
    subpage_types: ClassVar[list[str]] = ["website.ContentPage"]
    template = "website/content_page.html"

    content_panels: ClassVar = [*Page.content_panels, FieldPanel("body")]

    class Meta:
        verbose_name = _("content page")
        verbose_name_plural = _("content pages")


class DirectoryPage(BodyPage):
    """The member directory on the website (D-0193): its public fields, searchable, and a link to the members' view
    in the portal. Never cached: who is listed changes with memberships and opt-outs."""

    parent_page_types: ClassVar[list[str]] = ["website.HomePage", "website.SectionPage"]
    subpage_types: ClassVar[list[str]] = []
    max_count = 1
    template = "website/directory_page.html"

    content_panels: ClassVar = [*Page.content_panels, FieldPanel("body")]

    class Meta:
        verbose_name = _("member directory page")
        verbose_name_plural = _("member directory pages")

    def get_context(self, request, *args, **kwargs):
        from open_ams.directory import service
        from open_ams.directory.portal import page_context

        request.website_private = True
        context = super().get_context(request, *args, **kwargs)
        context["directory_public"] = service.is_public()
        if context["directory_public"]:
            context.update(page_context(request, public=True))
        return context


class NewsIndexPage(RoutablePageMixin, SharePage):
    """The news: its posts newest first, ten to a page, and an Atom feed at ``feed/``."""

    intro = models.TextField(_("introduction"), blank=True, max_length=500)

    parent_page_types: ClassVar[list[str]] = ["website.HomePage", "website.SectionPage"]
    subpage_types: ClassVar[list[str]] = ["website.NewsPost"]
    template = "website/news_index_page.html"

    content_panels: ClassVar = [*Page.content_panels, FieldPanel("intro")]
    search_fields: ClassVar = [*Page.search_fields, index.SearchField("intro")]

    class Meta:
        verbose_name = _("news index")
        verbose_name_plural = _("news indexes")

    def posts(self):
        return NewsPost.objects.child_of(self).live().public().order_by("-date", "-pk")

    @path("")
    def index_view(self, request):
        page = Paginator(self.posts(), NEWS_PER_PAGE).get_page(request.GET.get("page"))
        return self.render(request, context_overrides={"posts": page})

    @path("feed/")
    def feed_view(self, request):
        from open_ams.website.feeds import NewsFeed

        return NewsFeed(self)(request)


class NewsPost(BodyPage):
    """One news item: its date, a summary for the index and the feed, an optional image and a body."""

    date = models.DateField(_("date"), default=datetime.date.today)
    summary = models.TextField(_("summary"), max_length=300, help_text=_("Shown in the news list and the feed."))
    image = models.ForeignKey(
        "wagtailimages.Image",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("image"),
    )
    image_alt = models.CharField(
        _("image alt text"),
        max_length=250,
        blank=True,
        help_text=_("What the image shows, for people who cannot see it."),
    )
    image_decorative = models.BooleanField(
        _("decorative image"),
        default=False,
        help_text=_("Only for an image that adds nothing to the text: it gets no alt text."),
    )

    parent_page_types: ClassVar[list[str]] = ["website.NewsIndexPage"]
    subpage_types: ClassVar[list[str]] = []
    template = "website/news_post.html"

    content_panels: ClassVar = [
        *Page.content_panels,
        FieldPanel("date"),
        FieldPanel("summary"),
        MultiFieldPanel(
            [FieldPanel("image"), FieldPanel("image_alt"), FieldPanel("image_decorative")], heading=_("Image")
        ),
        FieldPanel("body"),
    ]
    search_fields: ClassVar = [*BodyPage.search_fields, index.SearchField("summary")]

    class Meta:
        verbose_name = _("news post")
        verbose_name_plural = _("news posts")

    def sharing(self) -> tuple | None:
        """The image for sharing, else the post's own image."""
        if not self.share_image_id and self.image_id:
            return self.image, self.image_alt
        return super().sharing()

    def clean(self) -> None:
        super().clean()
        if self.image_decorative:
            self.image_alt = ""
        elif self.image_id and not self.image_alt.strip():
            raise ValidationError({"image_alt": _("Give the alt text, or mark the image decorative.")})


def _default_retention_days() -> int:
    return settings.RETENTION_FORM_SUBMISSIONS_DAYS


class FormField(AbstractFormField):
    """One field of a form page, as editors build it."""

    page = ParentalKey("website.FormPage", on_delete=models.CASCADE, related_name="form_fields")


class FormPage(AbstractForm, SharePage):
    """A form built by editors (#131): a contact form, a sign-up for news, a question for the office.

    A post goes through the spam checks (``open_ams.website.forms``) before it is stored; staff are emailed through
    ``open_ams.notifications`` and the submission waits in "Needs attention" until marked done. Submissions are
    personal data: they are deleted after the form's retention period and are not in the reporting catalogue.
    Joining the association stays on the portal application (D-0038), which a page links to.
    """

    intro = StreamField(BodyBlock(), blank=True, verbose_name=_("introduction"))
    thank_you_text = models.TextField(
        _("thank-you text"), max_length=1000, blank=True, help_text=_("Shown after the form is sent.")
    )
    notify = models.CharField(
        _("email staff at"),
        max_length=500,
        blank=True,
        validators=[validate_to_address],
        help_text=_(
            "Addresses told of each submission, separated by commas. The email names the form and links to its "
            "submissions; it does not hold what was sent."
        ),
    )
    retention_days = models.PositiveIntegerField(
        _("keep submissions for (days)"),
        default=_default_retention_days,
        validators=[MinValueValidator(1), MaxValueValidator(3650)],
        help_text=_("Submissions older than this are deleted every night."),
    )

    parent_page_types: ClassVar[list[str]] = ["website.HomePage", "website.SectionPage"]
    subpage_types: ClassVar[list[str]] = []
    template = "website/form_page.html"
    landing_page_template = "website/form_page_landing.html"
    base_form_class = WebsiteFormPageForm  # the heading-order check (#134)

    content_panels: ClassVar = [
        *Page.content_panels,
        FieldPanel("intro"),
        InlinePanel("form_fields", label=_("Form fields")),
        FieldPanel("thank_you_text"),
        MultiFieldPanel(
            [FieldRowPanel([FieldPanel("notify"), FieldPanel("retention_days")])], heading=_("Submissions")
        ),
    ]
    search_fields: ClassVar = [*Page.search_fields, index.SearchField("intro")]

    class Meta:
        verbose_name = _("form page")
        verbose_name_plural = _("form pages")
        permissions = (("view_form_submissions", _("Can see and export website form submissions")),)

    def serve(self, request, *args, **kwargs):
        from open_ams.website import forms

        return forms.serve(self, request, *args, **kwargs)

    def notify_addresses(self) -> list[str]:
        return [address.strip() for address in self.notify.split(",") if address.strip()]


class Menu(models.Model):
    """A menu of links: the main menu in the header, the footer menu in the footer (one each)."""

    class Location(models.TextChoices):
        MAIN = "main", _("Main menu")
        FOOTER = "footer", _("Footer menu")

    location = models.CharField(_("where"), max_length=10, choices=Location.choices, unique=True)
    items = StreamField([("link", LinkBlock())], blank=True, verbose_name=_("links"))

    panels: ClassVar = [FieldPanel("location"), FieldPanel("items")]

    class Meta:
        verbose_name = _("menu")
        verbose_name_plural = _("menus")
        ordering = ("location",)

    def __str__(self) -> str:
        return str(self.get_location_display())


@register_setting(icon="mail", name="website-footer-settings")
class FooterSettings(BaseGenericSetting):
    """The contact details at the foot of every website page."""

    address = models.TextField(_("address"), blank=True, max_length=500)
    phone = models.CharField(_("phone"), max_length=40, blank=True)
    email = models.EmailField(_("email"), blank=True)
    note = models.CharField(_("note"), max_length=250, blank=True, help_text=_("A line such as opening hours."))

    class Meta:
        verbose_name = _("website footer")


ROBOTS_TXT = """User-agent: *
Disallow: /admin/
Disallow: /accounts/
Disallow: /api/
Disallow: /portal/
Disallow: /search/
"""


@register_setting(icon="search", name="website-search-engine-settings")
class SearchEngineSettings(BaseGenericSetting):
    """What the site tells search engines: the text of ``/robots.txt`` (#129)."""

    robots_txt = models.TextField(
        _("robots.txt"),
        default=ROBOTS_TXT,
        max_length=5000,
        help_text=_(
            "Which addresses search engines may visit. The address of the sitemap is added at the end. Members-only "
            "pages are never in the sitemap or the search results of those who may not see them."
        ),
    )

    class Meta:
        verbose_name = _("search engines")


@track()
class MembersOnly(models.Model):
    """A page (and the pages below it) limited to members (#130).

    It stands on a Wagtail view restriction of its own ("any logged-in user"), made on save and removed with it, so
    Wagtail sends visitors who are not signed in to the login page and leaves the page out of the sitemap, page
    listings and the public cache; ``open_ams.website.members_only`` then asks the permission service whether the
    signed-in person is admitted. Setting the page to public in the page explorer removes the rule too.
    """

    page = models.OneToOneField(
        Page, on_delete=models.CASCADE, related_name="members_only", verbose_name=_("page"),
        help_text=_("The pages below it are members-only too."),
    )  # fmt: skip
    restriction = models.OneToOneField(
        PageViewRestriction, on_delete=models.CASCADE, related_name="members_only", editable=False
    )
    membership_types = models.ManyToManyField(
        "memberships.MembershipType",
        blank=True,
        related_name="+",
        verbose_name=_("membership types"),
        help_text=_("Members holding a current membership of one of these types may see the page."),
    )
    groups = models.ManyToManyField(
        "groups.Group",
        blank=True,
        related_name="+",
        verbose_name=_("groups"),
        help_text=_(
            "People serving in one of these groups today may see the page too. With no type and no group chosen, "
            "any current member may see it."
        ),
    )

    panels: ClassVar = [FieldPanel("page"), FieldPanel("membership_types"), FieldPanel("groups")]

    class Meta:
        verbose_name = _("members-only page")
        verbose_name_plural = _("members-only pages")
        ordering = ("page__path",)

    def __str__(self) -> str:
        return self.page.title if self.page_id else ""

    def save(self, *args, **kwargs) -> None:
        with transaction.atomic():
            if self.restriction_id is None:
                self.restriction = PageViewRestriction.objects.create(
                    page_id=self.page_id, restriction_type=PageViewRestriction.LOGIN
                )
            elif self.restriction.page_id != self.page_id:
                self.restriction.page_id = self.page_id
                self.restriction.save(update_fields=["page"])
            super().save(*args, **kwargs)

    def clean(self) -> None:
        super().clean()
        if not self.page_id:
            return
        if self.page.depth < 2:
            raise ValidationError({"page": _("Choose a page of the website.")})
        others = PageViewRestriction.objects.filter(page_id=self.page_id)
        if self.restriction_id:
            others = others.exclude(pk=self.restriction_id)
        if others.exists():
            raise ValidationError(
                {"page": _("This page already has a privacy setting. Set it to public in the page explorer first.")}
            )


@receiver(post_delete, sender=MembersOnly)
def _remove_restriction(sender, instance: MembersOnly, **kwargs) -> None:
    """Deleting the rule (one or many) makes the page public again; a cascade from the restriction finds it gone."""
    PageViewRestriction.objects.filter(pk=instance.restriction_id).delete()
