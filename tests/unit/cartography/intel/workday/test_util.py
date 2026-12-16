import pytest

from cartography.intel.workday.util import workday_tenant_id


@pytest.mark.parametrize(
    "api_url, expected_tenant_id",
    [
        (
            "https://wd5-services1.myworkday.com/ccx/service/customreport2/example/ISU_Report/directory?format=json",
            "wd5-services1.myworkday.com/example",
        ),
        (
            "https://user:secret@workday.example.com/api/directory/?token=secret#top",
            "https://workday.example.com/api/directory",
        ),
    ],
)
def test_workday_tenant_id(api_url, expected_tenant_id):
    assert workday_tenant_id(api_url) == expected_tenant_id
