from cartography.intel.trufflehog.findings import transform_findings
from tests.data.trufflehog import GITHUB_RESULT

OTHER_TOKEN = "ghp_OTHERotherOTHERotherOTHERotherOTHER1"


def test_finding_id_does_not_change_with_the_secret_value():
    (original,) = transform_findings([GITHUB_RESULT], "report.json")
    (rotated,) = transform_findings(
        [{**GITHUB_RESULT, "Raw": OTHER_TOKEN}], "report.json"
    )

    assert original["id"] == rotated["id"]


def test_secrets_sharing_every_displayed_field_stay_separate_findings():
    findings = transform_findings(
        [GITHUB_RESULT, {**GITHUB_RESULT, "Raw": OTHER_TOKEN}],
        "report.json",
    )

    assert len({finding["id"] for finding in findings}) == 2
