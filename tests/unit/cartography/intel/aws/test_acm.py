from unittest.mock import MagicMock

from cartography.intel.aws import acm
from tests.data.aws import acm as test_data


def test_transform_acm_certificates():
    result = acm.transform_acm_certificates(
        [test_data.DESCRIBE_CERTIFICATE["Certificate"]],
        "us-east-1",
    )
    assert len(result) == 1
    cert = result[0]
    assert cert["Arn"] == "arn:aws:acm:us-east-1:000000000000:certificate/test-cert"
    assert cert["DomainName"] == "example.com"
    assert cert["Status"] == "ISSUED"
    assert cert["InUseBy"] == [
        "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/app/test-lb/abcd/efgh"
    ]
    assert cert["ELBV2ListenerArns"] == [
        "arn:aws:elasticloadbalancing:us-east-1:000000000000:listener/app/test-lb/abcd/efgh"
    ]


def test_certificate_inventory_includes_all_acm_key_families():
    session = MagicMock()
    client = session.client.return_value
    pages = client.get_paginator.return_value
    pages.paginate.return_value = [
        {"CertificateSummaryList": [{"CertificateArn": "ec-cert"}]}
    ]
    client.describe_certificate.return_value = {
        "Certificate": {"CertificateArn": "ec-cert", "KeyAlgorithm": "EC_secp384r1"}
    }
    certs = acm.get_acm_certificates(session, "us-east-1")
    assert set(pages.paginate.call_args.kwargs["Includes"]["keyTypes"]) == {
        "RSA_1024",
        "RSA_2048",
        "RSA_3072",
        "RSA_4096",
        "EC_prime256v1",
        "EC_secp384r1",
        "EC_secp521r1",
    }
    assert (
        acm.transform_acm_certificates(certs, "us-east-1")[0]["KeyAlgorithm"]
        == "EC_secp384r1"
    )
