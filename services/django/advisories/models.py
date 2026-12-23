from django.db import models


class Feed(models.Model):
    source = models.CharField(max_length=8, primary_key=True)
    checked = models.DateTimeField(null=True)
    succeeded = models.DateTimeField(null=True)
    published = models.DateTimeField(null=True)
    digest = models.CharField(max_length=64, blank=True)
    error = models.CharField(max_length=80, blank=True)


class Advisory(models.Model):
    cve = models.CharField(primary_key=True, max_length=32)
    # Only the CNA's own CVSS base score is used.
    score = models.FloatField(null=True)
    scale = models.CharField(max_length=8, blank=True)
    withdrawn = models.BooleanField(default=False)


class Citation(models.Model):
    checked = models.DateTimeField(null=True)
    advisory = models.ForeignKey(
        Advisory, on_delete=models.CASCADE, related_name="citations"
    )
    source = models.CharField(max_length=8, db_index=True)
    reference = models.CharField(max_length=96)
    summary = models.TextField()
    action = models.TextField(blank=True)
    updated = models.DateTimeField()
    digest = models.CharField(max_length=64)
    affected = models.JSONField(default=list)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source", "reference", "advisory"], name="one_citation_per_cve"
            )
        ]
        ordering = ["source", "reference"]


class VendorReview(models.Model):
    agent = models.ForeignKey("agents.Agent", on_delete=models.PROTECT)
    observed = models.DateTimeField()
    digest = models.CharField(max_length=64)
    package_count = models.PositiveIntegerField()
    received = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["agent", "observed"], name="one_vendor_review_per_time"
            )
        ]


class PackageStatus(models.Model):
    review = models.ForeignKey(
        VendorReview, on_delete=models.PROTECT, related_name="packages"
    )
    advisory = models.ForeignKey(
        Advisory, on_delete=models.PROTECT, related_name="statuses"
    )
    package = models.CharField(max_length=128)
    installed = models.CharField(max_length=128)
    fixed = models.CharField(max_length=128, blank=True)
    status = models.CharField(max_length=24)
    reference = models.CharField(max_length=160)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["review", "package", "advisory"],
                name="one_review_per_package_cve",
            )
        ]
