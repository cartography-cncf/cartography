from tests.data.aws.ecr import MANIFEST_LIST_AMD64_DIGEST
from tests.data.aws.ecr import MANIFEST_LIST_ARM64_DIGEST
from tests.data.aws.ecr import MANIFEST_LIST_DIGEST

# The platform images and the manifest list of the multi-arch ECR fixture.
IMAGE_DIGEST = MANIFEST_LIST_AMD64_DIGEST
OTHER_IMAGE_DIGEST = MANIFEST_LIST_ARM64_DIGEST
LAYER_DIGEST = "sha256:" + "e" * 64
AWS_ACCESS_KEY_ID = "AKIAEXAMPLEEXAMPLE01"
AWS_SECRET_ACCESS_KEY = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
GITHUB_TOKEN = "ghp_EXAMPLEexampleEXAMPLEexampleEXAMPLE0"


def _docker_metadata(image_digest: str, file_path: str) -> dict:
    return {
        "Data": {
            "Docker": {
                "file": file_path,
                "image": "123456789012.dkr.ecr.us-east-1.amazonaws.com/api",
                "layer": LAYER_DIGEST,
                "tag": image_digest,
            },
        },
    }


AWS_RESULT = {
    "SourceMetadata": _docker_metadata(IMAGE_DIGEST, "/app/.env"),
    "SourceID": 1,
    "SourceType": 2,
    "SourceName": "trufflehog - docker",
    "DetectorType": 2,
    "DetectorName": "AWS",
    "DetectorDescription": "AWS (Amazon Web Services) is a cloud computing platform.",
    "DecoderName": "PLAIN",
    "Verified": True,
    "VerificationFromCache": False,
    "Raw": AWS_ACCESS_KEY_ID,
    "RawV2": f"{AWS_ACCESS_KEY_ID}:{AWS_SECRET_ACCESS_KEY}",
    "Redacted": AWS_ACCESS_KEY_ID,
    "ExtraData": {
        "account": "123456789012",
        "arn": "arn:aws:iam::123456789012:user/deploy",
        "resource_type": "Access key",
        "rotation_guide": "https://howtorotate.com/docs/tutorials/aws/",
        "user_id": "AIDAEXAMPLEEXAMPLE01",
    },
    "StructuredData": None,
    "SecretParts": {
        "access_key_id": AWS_ACCESS_KEY_ID,
        "secret_access_key": AWS_SECRET_ACCESS_KEY,
    },
}

GITHUB_RESULT = {
    "SourceMetadata": _docker_metadata(
        IMAGE_DIGEST,
        "image-metadata:history:4:created-by",
    ),
    "SourceID": 1,
    "SourceType": 2,
    "SourceName": "trufflehog - docker",
    "DetectorType": 8,
    "DetectorName": "Github",
    "DetectorDescription": "GitHub is a web-based platform for version control.",
    "DecoderName": "BASE64",
    "Verified": False,
    "VerificationError": "context deadline exceeded",
    "VerificationFromCache": False,
    "Raw": GITHUB_TOKEN,
    "RawV2": "",
    "Redacted": "",
    "ExtraData": None,
    "StructuredData": None,
}

TAG_ONLY_RESULT = {
    **GITHUB_RESULT,
    "SourceMetadata": {
        "Data": {
            "Docker": {
                "file": "/root/.git-credentials",
                "image": "ghcr.io/example/api",
                "layer": LAYER_DIGEST,
                "tag": "latest",
            },
        },
    },
}

OTHER_IMAGE_RESULT = {
    **GITHUB_RESULT,
    "SourceMetadata": _docker_metadata(OTHER_IMAGE_DIGEST, "/srv/config.yaml"),
    "DecoderName": "PLAIN",
    "Raw": GITHUB_TOKEN[:-1] + "1",
}

MANIFEST_LIST_RESULT = {
    **AWS_RESULT,
    "SourceMetadata": _docker_metadata(MANIFEST_LIST_DIGEST, "/etc/app.conf"),
}
