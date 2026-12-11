from datetime import datetime
from datetime import timezone

LIST_FINDINGS_NETWORK = [
    {
        "awsAccountId": "123456789011",
        "description": "string",
        "epss": {
            "score": 123.0,
        },
        "exploitAvailable": "NO",
        "exploitabilityDetails": {
            "lastKnownExploitAt": datetime(2015, 1, 1),
        },
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/0123456789abcdef0123456789abc123",
        "firstObservedAt": datetime(2015, 1, 1),
        "fixAvailable": "YES",
        "inspectorScore": 123.0,
        "inspectorScoreDetails": {
            "adjustedCvss": {
                "adjustments": [
                    {
                        "metric": "string",
                        "reason": "string",
                    },
                ],
                "cvssSource": "string",
                "score": 123.0,
                "scoreSource": "string",
                "scoringVector": "string",
                "version": "string",
            },
        },
        "lastObservedAt": datetime(2015, 1, 1),
        "networkReachabilityDetails": {
            "networkPath": {
                "steps": [
                    {
                        "componentId": "string",
                        "componentType": "string",
                    },
                ],
            },
            "openPortRange": {
                "begin": 123,
                "end": 124,
            },
            "protocol": "TCP",
        },
        "remediation": {
            "recommendation": {
                "Url": "https://cve.mitre.org/cgi-bin/cvename.cgi?name=CVE-2008-4250",
                "text": "string",
            },
        },
        "resources": [
            {
                "details": {
                    "awsEc2Instance": {
                        "iamInstanceProfileArn": "string",
                        "imageId": "string",
                        "ipV4Addresses": [
                            "string",
                        ],
                        "ipV6Addresses": [
                            "string",
                        ],
                        "keyName": "string",
                        "launchedAt": datetime(2015, 1, 1),
                        "platform": "string",
                        "subnetId": "string",
                        "type": "string",
                        "vpcId": "string",
                    },
                    "awsEcrContainerImage": {
                        "architecture": "string",
                        "author": "string",
                        "imageHash": "string",
                        "imageTags": [
                            "string",
                        ],
                        "platform": "string",
                        "pushedAt": datetime(2015, 1, 1),
                        "registry": "string",
                        "repositoryName": "string",
                    },
                },
                "id": "i-instanceid",
                "partition": "string",
                "region": "string",
                "tags": {
                    "string": "string",
                },
                "type": "AWS_EC2_INSTANCE",
            },
        ],
        "severity": "INFORMATIONAL",
        "status": "ACTIVE",
        "title": "string",
        "type": "NETWORK_REACHABILITY",
        "updatedAt": datetime(2015, 1, 1),
    },
]

LIST_FINDINGS_EC2_PACKAGE = [
    {
        "awsAccountId": "123456789012",
        "description": "The NFSv4 implementation in the Linux kernel through "
        "4.11.1 allows local users to cause a denial of service "
        "(resource consumption) by leveraging improper channel "
        "callback shutdown when unmounting an NFSv4 filesystem, aka "
        'a "module reference and kernel daemon" leak.',
        "epss": {
            "score": 0.42,
        },
        "exploitAvailable": "YES",
        "exploitabilityDetails": {
            "lastKnownExploitAt": datetime(2022, 5, 4, 16, 23, 3, 692000),
        },
        "findingArn": "arn:aws:inspector2:us-west-2:123456789012:finding/7123456789abcdef0123456789abc456",
        "firstObservedAt": datetime(2022, 5, 4, 16, 23, 3, 692000),
        "fixAvailable": "PARTIAL",
        "inspectorScore": 5.5,
        "inspectorScoreDetails": {
            "adjustedCvss": {
                "adjustments": [],
                "cvssSource": "REDHAT_CVE",
                "score": 5.5,
                "scoreSource": "REDHAT_CVE",
                "scoringVector": "CVSS:3.0/AV:L/AC:L/PR:L/UI:N/S:U/C:N/I:N/A:H",
                "version": "3.0",
            },
        },
        "lastObservedAt": datetime(2022, 5, 4, 16, 23, 3, 692000),
        "packageVulnerabilityDetails": {
            "cvss": [
                {
                    "baseScore": 5.5,
                    "scoringVector": "CVSS:3.0/AV:L/AC:L/PR:L/UI:N/S:U/C:N/I:N/A:H",
                    "source": "REDHAT_CVE",
                    "version": "3.0",
                },
                {
                    "baseScore": 4.9,
                    "scoringVector": "AV:L/AC:L/Au:N/C:N/I:N/A:C",
                    "source": "NVD",
                    "version": "2.0",
                },
                {
                    "baseScore": 5.5,
                    "scoringVector": "CVSS:3.0/AV:L/AC:L/PR:L/UI:N/S:U/C:N/I:N/A:H",
                    "source": "NVD",
                    "version": "3.0",
                },
            ],
            "referenceUrls": [],
            "relatedVulnerabilities": [],
            "source": "REDHAT_CVE",
            "sourceUrl": "https://access.redhat.com/security/cve/CVE-2017-9059",
            "vendorCreatedAt": datetime(2017, 4, 25, 17, 0),
            "vendorSeverity": "Moderate",
            "vulnerabilityId": "CVE-2017-9059",
            "vulnerablePackages": [
                {
                    "arch": "X86_64",
                    "epoch": 0,
                    "name": "kernel-tools",
                    "packageManager": "OS",
                    "release": "6.29.amzn1",
                    "version": "4.9.17",
                    "fixedInVersion": "0:4.9.18-6.30.amzn1.X86_64",
                    "remediation": "Upgrade your installed software packages to the proposed fixed in version and release.\n\nyum update kernel\n\nyum update kernel-tools",
                },
                {
                    "arch": "X86_64",
                    "epoch": 0,
                    "name": "kernel",
                    "packageManager": "OS",
                    "release": "6.29.amzn1",
                    "version": "4.9.17",
                    "fixedInVersion": "0:4.9.18-6.30.amzn1.X86_64",
                    "remediation": "Upgrade your installed software packages to the proposed fixed in version and release.\n\nyum update kernel\n\nyum update kernel-tools",
                },
            ],
        },
        "remediation": {"recommendation": {"text": "None Provided"}},
        "resources": [
            {
                "details": {
                    "awsEc2Instance": {
                        "iamInstanceProfileArn": "arn:aws:iam::123456789012:instance-profile/InspectorTestingRole",
                        "imageId": "ami-00700700",
                        "ipV4Addresses": ["10.0.1.3"],
                        "ipV6Addresses": [],
                        "keyName": "InspectorTest",
                        "launchedAt": datetime(2022, 5, 4, 16, 15, 41),
                        "platform": "AMAZON_LINUX",
                        "subnetId": "subnet-11203981029833100",
                        "type": "t2.micro",
                        "vpcId": "vpc-11203981029822100",
                    },
                },
                "id": "i-88503981029833100",
                "partition": "aws",
                "region": "us-west-2",
                "tags": {},
                "type": "AWS_EC2_INSTANCE",
            },
        ],
        "severity": "MEDIUM",
        "status": "ACTIVE",
        "title": "CVE-2017-9059 - kernel-tools, kernel",
        "type": "PACKAGE_VULNERABILITY",
        "updatedAt": datetime(2022, 5, 4, 16, 23, 3, 692000),
    },
    {
        "awsAccountId": "123456789011",
        "description": "A buffer overflow vulnerability in OpenSSL allows remote attackers "
        "to execute arbitrary code or cause a denial of service via crafted "
        "SSL/TLS handshake messages.",
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/f123456789abcdef0123456789abc789",
        "firstObservedAt": datetime(2022, 5, 4, 16, 23, 3, 692000),
        "inspectorScore": 7.5,
        "inspectorScoreDetails": {
            "adjustedCvss": {
                "adjustments": [],
                "cvssSource": "NVD",
                "score": 7.5,
                "scoreSource": "NVD",
                "scoringVector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N",
                "version": "3.1",
            },
        },
        "lastObservedAt": datetime(2022, 5, 4, 16, 23, 3, 692000),
        "packageVulnerabilityDetails": {
            "cvss": [
                {
                    "baseScore": 7.5,
                    "scoringVector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:N",
                    "source": "NVD",
                    "version": "3.1",
                },
            ],
            "referenceUrls": ["https://nvd.nist.gov/vuln/detail/CVE-2023-1234"],
            "relatedVulnerabilities": [],
            "source": "NVD",
            "sourceUrl": "https://nvd.nist.gov/vuln/detail/CVE-2023-1234",
            "vendorCreatedAt": datetime(2023, 1, 15, 10, 0),
            "vendorSeverity": "High",
            "vulnerabilityId": "CVE-2023-1234",
            "vulnerablePackages": [
                {
                    "arch": "X86_64",
                    "epoch": 0,
                    "name": "openssl",
                    "packageManager": "OS",
                    "release": "1.amzn2",
                    "version": "1.0.2k",
                },
            ],
        },
        "remediation": {
            "recommendation": {"text": "Update to the latest version of OpenSSL"},
        },
        "resources": [
            {
                "details": {
                    "awsEc2Instance": {
                        "iamInstanceProfileArn": "arn:aws:iam::123456789011:instance-profile/InspectorTestingRole",
                        "imageId": "ami-00800800",
                        "ipV4Addresses": ["10.0.1.4"],
                        "ipV6Addresses": [],
                        "keyName": "InspectorTest",
                        "launchedAt": datetime(2022, 5, 4, 16, 15, 41),
                        "platform": "AMAZON_LINUX_2",
                        "subnetId": "subnet-11203981029833100",
                        "type": "t2.micro",
                        "vpcId": "vpc-11203981029822100",
                    },
                },
                "id": "i-88503981029833101",
                "partition": "aws",
                "region": "us-west-2",
                "tags": {},
                "type": "AWS_EC2_INSTANCE",
            },
        ],
        "severity": "HIGH",
        "status": "ACTIVE",
        "title": "CVE-2023-1234 - openssl",
        "type": "PACKAGE_VULNERABILITY",
        "updatedAt": datetime(2022, 5, 4, 16, 23, 3, 692000),
    },
]

# Two findings on one image: an OS package from the image's Debian base layer and an
# npm package from its dependency layer.
LIST_FINDINGS_ECR_PACKAGE = [
    {
        "awsAccountId": "123456789011",
        "description": "Issue summary: Processing a maliciously formatted PKCS12 file "
        "may lead OpenSSL to crash leading to a potential Denial of Service attack.",
        "epss": {"score": 0.00043},
        "exploitAvailable": "NO",
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/a123456789abcdef0123456789abc001",
        "firstObservedAt": datetime(2024, 2, 1, 9, 30, 0, 125000),
        "fixAvailable": "YES",
        "inspectorScore": 5.5,
        "inspectorScoreDetails": {
            "adjustedCvss": {
                "adjustments": [],
                "cvssSource": "NVD",
                "score": 5.5,
                "scoreSource": "NVD",
                "scoringVector": "CVSS:3.1/AV:L/AC:L/PR:N/UI:R/S:U/C:N/I:N/A:H",
                "version": "3.1",
            },
        },
        "lastObservedAt": datetime(2024, 2, 3, 9, 30, 0, 125000),
        "packageVulnerabilityDetails": {
            "cvss": [
                {
                    "baseScore": 5.5,
                    "scoringVector": "CVSS:3.1/AV:L/AC:L/PR:N/UI:R/S:U/C:N/I:N/A:H",
                    "source": "NVD",
                    "version": "3.1",
                },
            ],
            "referenceUrls": [
                "https://security-tracker.debian.org/tracker/CVE-2024-0727"
            ],
            "relatedVulnerabilities": [],
            "source": "DEBIAN_CVE",
            "sourceUrl": "https://security-tracker.debian.org/tracker/CVE-2024-0727",
            "vendorCreatedAt": datetime(2024, 1, 26, 9, 15),
            "vendorSeverity": "unimportant",
            "vulnerabilityId": "CVE-2024-0727",
            "vulnerablePackages": [
                {
                    "arch": "AMD64",
                    "epoch": 0,
                    "name": "openssl",
                    "packageManager": "OS",
                    "release": "1~deb12u1",
                    "version": "3.0.11",
                    "fixedInVersion": "0:3.0.13-1~deb12u1",
                    "remediation": "apt-get update && apt-get upgrade",
                    "sourceLayerHash": "sha256:0b1a4a3c1f0d6e7b8a9c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a",
                },
            ],
        },
        "remediation": {"recommendation": {"text": "None Provided"}},
        "resources": [
            {
                "details": {
                    "awsEcrContainerImage": {
                        "architecture": "amd64",
                        "imageHash": "sha256:1111111111111111111111111111111111111111111111111111111111111111",
                        "imageTags": ["v1"],
                        "platform": "DEBIAN_12",
                        "pushedAt": datetime(2024, 2, 1, 9, 0),
                        "registry": "123456789011",
                        "repositoryName": "team/api",
                    },
                },
                "id": "arn:aws:ecr:us-west-2:123456789011:repository/team/api/"
                "sha256:1111111111111111111111111111111111111111111111111111111111111111",
                "partition": "aws",
                "region": "us-west-2",
                "tags": {},
                "type": "AWS_ECR_CONTAINER_IMAGE",
            },
        ],
        "severity": "MEDIUM",
        "status": "ACTIVE",
        "title": "CVE-2024-0727 - openssl",
        "type": "PACKAGE_VULNERABILITY",
        "updatedAt": datetime(2024, 2, 3, 9, 30, 0, 125000),
    },
    {
        "awsAccountId": "123456789011",
        "description": "Versions of the package lodash before 4.17.21 are vulnerable "
        "to Command Injection via the template function.",
        "epss": {"score": 0.0123},
        "exploitAvailable": "YES",
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/b123456789abcdef0123456789abc002",
        "firstObservedAt": datetime(2024, 2, 1, 9, 30, 0, 125000),
        "fixAvailable": "YES",
        "inspectorScore": 7.2,
        "inspectorScoreDetails": {
            "adjustedCvss": {
                "adjustments": [],
                "cvssSource": "NVD",
                "score": 7.2,
                "scoreSource": "NVD",
                "scoringVector": "CVSS:3.1/AV:N/AC:L/PR:H/UI:N/S:U/C:H/I:H/A:H",
                "version": "3.1",
            },
        },
        "lastObservedAt": datetime(2024, 2, 3, 9, 30, 0, 125000),
        "packageVulnerabilityDetails": {
            "cvss": [
                {
                    "baseScore": 7.2,
                    "scoringVector": "CVSS:3.1/AV:N/AC:L/PR:H/UI:N/S:U/C:H/I:H/A:H",
                    "source": "NVD",
                    "version": "3.1",
                },
            ],
            "referenceUrls": ["https://github.com/advisories/GHSA-35jh-r3h4-6jhm"],
            "relatedVulnerabilities": ["GHSA-35jh-r3h4-6jhm"],
            "source": "NVD",
            "sourceUrl": "https://nvd.nist.gov/vuln/detail/CVE-2021-23337",
            "vendorCreatedAt": datetime(2021, 2, 15, 13, 15),
            "vendorSeverity": "HIGH",
            "vulnerabilityId": "CVE-2021-23337",
            "vulnerablePackages": [
                {
                    "epoch": 0,
                    "filePath": "app/node_modules/lodash/package.json",
                    "name": "lodash",
                    "packageManager": "NODEPKG",
                    "version": "4.17.20",
                    "fixedInVersion": "4.17.21",
                    "remediation": "Upgrade lodash to 4.17.21",
                    "sourceLayerHash": "sha256:7c9e1d2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d",
                },
            ],
        },
        "remediation": {"recommendation": {"text": "None Provided"}},
        "resources": [
            {
                "details": {
                    "awsEcrContainerImage": {
                        "architecture": "amd64",
                        "imageHash": "sha256:1111111111111111111111111111111111111111111111111111111111111111",
                        "imageTags": ["v1"],
                        "platform": "DEBIAN_12",
                        "pushedAt": datetime(2024, 2, 1, 9, 0),
                        "registry": "123456789011",
                        "repositoryName": "team/api",
                    },
                },
                "id": "arn:aws:ecr:us-west-2:123456789011:repository/team/api/"
                "sha256:1111111111111111111111111111111111111111111111111111111111111111",
                "partition": "aws",
                "region": "us-west-2",
                "tags": {},
                "type": "AWS_ECR_CONTAINER_IMAGE",
            },
        ],
        "severity": "HIGH",
        "status": "ACTIVE",
        "title": "CVE-2021-23337 - lodash",
        "type": "PACKAGE_VULNERABILITY",
        "updatedAt": datetime(2024, 2, 3, 9, 30, 0, 125000),
    },
]

LAMBDA_FUNCTION_ARN = "arn:aws:lambda:us-west-2:123456789011:function:api-handler"

_LAMBDA_RESOURCE = {
    "details": {
        "awsLambdaFunction": {
            "functionName": "api-handler",
            "runtime": "PYTHON_3_12",
            "version": "$LATEST",
        },
    },
    "id": f"{LAMBDA_FUNCTION_ARN}:$LATEST",
    "partition": "aws",
    "region": "us-west-2",
    "type": "AWS_LAMBDA_FUNCTION",
}

LIST_FINDINGS_LAMBDA = [
    {
        "awsAccountId": "123456789011",
        "description": "Requests forwards proxy credentials to the destination server.",
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/c123456789abcdef0123456789abc001",
        "firstObservedAt": datetime(2024, 3, 1, 8, 0),
        "fixAvailable": "YES",
        "lastObservedAt": datetime(2024, 3, 2, 8, 0),
        "packageVulnerabilityDetails": {
            "referenceUrls": ["https://nvd.nist.gov/vuln/detail/CVE-2023-32681"],
            "relatedVulnerabilities": [],
            "source": "NVD",
            "sourceUrl": "https://nvd.nist.gov/vuln/detail/CVE-2023-32681",
            "vendorSeverity": "MEDIUM",
            "vulnerabilityId": "CVE-2023-32681",
            "vulnerablePackages": [
                {
                    "name": "requests",
                    "packageManager": "PYTHONPKG",
                    "version": "2.28.0",
                    "fixedInVersion": "2.31.0",
                    "filePath": "requirements.txt",
                },
            ],
        },
        "resources": [_LAMBDA_RESOURCE],
        "severity": "MEDIUM",
        "status": "ACTIVE",
        "title": "CVE-2023-32681 - requests",
        "type": "PACKAGE_VULNERABILITY",
        "updatedAt": datetime(2024, 3, 2, 8, 0),
    },
    {
        "awsAccountId": "123456789011",
        "codeVulnerabilityDetails": {
            "cwes": ["CWE-89"],
            "detectorId": "python/sql-injection@v1.0",
            "detectorName": "SQL injection",
            "detectorTags": ["injection"],
            "filePath": {
                "endLine": 42,
                "fileName": "handler.py",
                "filePath": "app/handler.py",
                "startLine": 40,
            },
            "ruleId": "python-sql-injection",
        },
        "description": "User input reaches a SQL query without parameterization.",
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/c123456789abcdef0123456789abc002",
        "firstObservedAt": datetime(2024, 3, 1, 8, 0),
        "lastObservedAt": datetime(2024, 3, 2, 8, 0),
        "resources": [_LAMBDA_RESOURCE],
        "severity": "HIGH",
        "status": "ACTIVE",
        "title": "CWE-89 - SQL injection",
        "type": "CODE_VULNERABILITY",
        "updatedAt": datetime(2024, 3, 2, 8, 0),
    },
]

# Findings as the Inspector API returns them, taken from real accounts with every
# account, resource, name, address, and finding ID replaced.
LIST_FINDINGS_OBSERVED = [
    {
        "awsAccountId": "123456789011",
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/259e21c47841b1417fe6149bd96e1b8c",
        "firstObservedAt": datetime(
            2026, 12, 10, 19, 40, 6, 948000, tzinfo=timezone.utc
        ),
        "lastObservedAt": datetime(
            2026, 12, 10, 19, 40, 6, 948000, tzinfo=timezone.utc
        ),
        "updatedAt": datetime(2026, 12, 10, 19, 40, 6, 948000, tzinfo=timezone.utc),
        "severity": "HIGH",
        "status": "ACTIVE",
        "type": "PACKAGE_VULNERABILITY",
        "resources": [
            {
                "type": "AWS_EC2_INSTANCE",
                "partition": "aws",
                "region": "us-west-2",
                "id": "i-00000000000000002",
                "details": {
                    "awsEc2Instance": {
                        "imageId": "ami-00000000000000002",
                        "ipV4Addresses": ["10.0.0.4", "10.0.0.5"],
                        "ipV6Addresses": [],
                        "launchedAt": datetime(
                            2026, 12, 9, 18, 45, 37, tzinfo=timezone.utc
                        ),
                        "platform": "AMAZON_LINUX_2023",
                        "subnetId": "subnet-00000000000000002",
                        "type": "t4g.medium",
                        "vpcId": "vpc-00000000000000002",
                        "iamInstanceProfileArn": "arn:aws:iam::123456789011:instance-profile/app-2",
                    }
                },
            }
        ],
        "fixAvailable": "YES",
        "exploitAvailable": "NO",
        "title": "ALAS2023-2026-3601 - libyaml",
        "description": "Package updates are available for Amazon Linux 2023 that fix the following vulnerabilities: CVE-2026-44842: Limit depth of nesting by default\n\nEach nesting level increases the stack and the number of previous starting events that the parser has to check.",
        "packageVulnerabilityDetails": {
            "vulnerabilityId": "ALAS2023-2026-3601",
            "vulnerablePackages": [
                {
                    "name": "libyaml",
                    "version": "0.2.5",
                    "epoch": 0,
                    "release": "5.amzn2023.0.2",
                    "arch": "AARCH64",
                    "packageManager": "OS",
                    "fixedInVersion": "0:0.2.5-5.amzn2023.0.3",
                    "remediation": "Update affected packages to fixed version (or newer).",
                }
            ],
            "source": "ALAS2023",
            "cvss": [],
            "relatedVulnerabilities": [],
            "sourceUrl": "https://alas.aws.amazon.com/AL2023/ALAS2023-2026-3601.html",
            "vendorSeverity": "high",
            "vendorCreatedAt": datetime(2026, 12, 9, 9, 0, 0, tzinfo=timezone.utc),
            "vendorUpdatedAt": datetime(2026, 12, 8, 23, 14, 11, tzinfo=timezone.utc),
            "referenceUrls": [
                "https://alas.aws.amazon.com/AL2023/ALAS2023-2026-3601.html"
            ],
        },
        "remediation": {"recommendation": {"text": "None Provided"}},
    },
    {
        "awsAccountId": "123456789011",
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/e40935c0c78fc3e4086f9c5af8ea10c9",
        "firstObservedAt": datetime(
            2025, 3, 27, 17, 28, 54, 204000, tzinfo=timezone.utc
        ),
        "lastObservedAt": datetime(
            2025, 4, 28, 16, 26, 56, 966000, tzinfo=timezone.utc
        ),
        "updatedAt": datetime(2025, 4, 28, 16, 26, 56, 967000, tzinfo=timezone.utc),
        "severity": "MEDIUM",
        "status": "ACTIVE",
        "type": "PACKAGE_VULNERABILITY",
        "resources": [
            {
                "type": "AWS_EC2_INSTANCE",
                "partition": "aws",
                "region": "us-west-2",
                "id": "i-00000000000000008",
                "details": {
                    "awsEc2Instance": {
                        "imageId": "ami-00000000000000006",
                        "ipV4Addresses": ["10.0.0.15"],
                        "ipV6Addresses": [],
                        "launchedAt": datetime(
                            2023, 5, 5, 18, 15, 6, tzinfo=timezone.utc
                        ),
                        "platform": "AMAZON_LINUX_2023",
                        "subnetId": "subnet-00000000000000006",
                        "type": "t3.medium",
                        "vpcId": "vpc-00000000000000004",
                        "iamInstanceProfileArn": "arn:aws:iam::123456789011:instance-profile/app-4",
                        "keyName": "app-key",
                    }
                },
            }
        ],
        "fixAvailable": "YES",
        "exploitAvailable": "NO",
        "epss": {"score": 0.00097},
        "inspectorScore": 4.1,
        "inspectorScoreDetails": {
            "adjustedCvss": {
                "scoreSource": "AMAZON_CVE",
                "cvssSource": "AMAZON_CVE",
                "version": "3.1",
                "score": 4.1,
                "scoringVector": "CVSS:3.1/AV:L/AC:H/PR:H/UI:N/S:U/C:N/I:H/A:N",
                "adjustments": [],
            }
        },
        "title": "CVE-2024-42098 - kernel",
        "description": "In the Linux kernel, the following vulnerability has been resolved:\n\ncrypto: ecdh - explicitly zeroize private_key",
        "packageVulnerabilityDetails": {
            "vulnerabilityId": "CVE-2024-42098",
            "vulnerablePackages": [
                {
                    "name": "kernel",
                    "version": "6.1.25",
                    "epoch": 0,
                    "release": "37.47.amzn2023",
                    "arch": "X86_64",
                    "packageManager": "OS",
                    "fixedInVersion": "0:6.1.97-104.177.amzn2023",
                    "remediation": "sudo dnf check-update",
                }
            ],
            "source": "AMAZON_CVE",
            "cvss": [
                {
                    "baseScore": 4.1,
                    "scoringVector": "CVSS:3.1/AV:L/AC:H/PR:H/UI:N/S:U/C:N/I:H/A:N",
                    "version": "3.1",
                    "source": "AMAZON_CVE",
                }
            ],
            "relatedVulnerabilities": ["ALAS2023-2024-714"],
            "sourceUrl": "https://alas.aws.amazon.com/cve/json/v1/CVE-2024-42098.json",
            "vendorSeverity": "Medium",
            "vendorCreatedAt": datetime(2024, 7, 29, 0, 0, 0, tzinfo=timezone.utc),
            "vendorUpdatedAt": datetime(2024, 12, 18, 0, 0, 0, tzinfo=timezone.utc),
            "referenceUrls": ["https://alas.aws.amazon.com/AL2023/ALAS-2024-714.html"],
        },
        "remediation": {"recommendation": {"text": "None Provided"}},
    },
    {
        "awsAccountId": "123456789011",
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/1eefbeed541360e81d782d3fbb0e7f9d",
        "firstObservedAt": datetime(
            2026, 9, 30, 18, 56, 29, 781000, tzinfo=timezone.utc
        ),
        "lastObservedAt": datetime(
            2026, 12, 10, 4, 23, 23, 301000, tzinfo=timezone.utc
        ),
        "updatedAt": datetime(2026, 12, 10, 4, 23, 23, 301000, tzinfo=timezone.utc),
        "severity": "HIGH",
        "status": "ACTIVE",
        "type": "PACKAGE_VULNERABILITY",
        "resources": [
            {
                "type": "AWS_LAMBDA_FUNCTION",
                "partition": "aws",
                "region": "us-west-2",
                "id": "arn:aws:lambda:us-west-2:123456789011:function:function-2:$LATEST",
                "details": {
                    "awsLambdaFunction": {
                        "architectures": ["ARM64"],
                        "codeSha256": "1665889a2ccb34fa6f25ea324de7f3095a9a265b1d0d",
                        "executionRoleArn": "arn:aws:iam::123456789011:role/function-2-role",
                        "functionName": "function-2",
                        "lastModifiedAt": datetime(
                            2026, 12, 10, 4, 20, 5, tzinfo=timezone.utc
                        ),
                        "layers": [],
                        "packageType": "ZIP",
                        "runtime": "NODEJS_20_X",
                        "version": "$LATEST",
                    }
                },
            }
        ],
        "fixAvailable": "YES",
        "exploitAvailable": "NO",
        "inspectorScore": 7.5,
        "inspectorScoreDetails": {
            "adjustedCvss": {
                "scoreSource": "GITHUB",
                "cvssSource": "GITHUB",
                "version": "3.1",
                "score": 7.5,
                "scoringVector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H",
                "adjustments": [],
            }
        },
        "title": "GHSA-8238-w5pm-2374 - adm-zip, adm-zip",
        "description": "## Summary\n\nDenial of Service in `adm-zip`'s async decompression API allows an unauthenticated attacker to crash the entire Node.js host process by supplying a single malformed ZIP file.",
        "packageVulnerabilityDetails": {
            "vulnerabilityId": "GHSA-8238-w5pm-2374",
            "vulnerablePackages": [
                {
                    "name": "adm-zip",
                    "version": "0.5.16",
                    "epoch": 0,
                    "packageManager": "NODE",
                    "fixedInVersion": "0.6.1",
                    "remediation": "Update affected packages to fixed version (or newer).",
                    "filePath": "node_modules/adm-zip/package.json",
                },
                {
                    "name": "adm-zip",
                    "version": "0.5.9",
                    "epoch": 0,
                    "packageManager": "NODE",
                    "fixedInVersion": "0.6.1",
                    "remediation": "Update affected packages to fixed version (or newer).",
                    "filePath": "node_modules/dep/dep/dep/package-lock.json",
                },
            ],
            "source": "GITHUB",
            "cvss": [
                {
                    "baseScore": 7.5,
                    "scoringVector": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H",
                    "version": "3.1",
                    "source": "GITHUB",
                }
            ],
            "relatedVulnerabilities": [],
            "sourceUrl": "https://github.com/advisories/GHSA-8238-w5pm-2374",
            "vendorSeverity": "high",
            "vendorCreatedAt": datetime(2026, 9, 29, 23, 10, 9, tzinfo=timezone.utc),
            "vendorUpdatedAt": datetime(2026, 9, 29, 23, 10, 9, tzinfo=timezone.utc),
            "referenceUrls": ["https://github.com/advisories/GHSA-8238-w5pm-2374"],
        },
        "remediation": {"recommendation": {"text": "None Provided"}},
    },
    {
        "awsAccountId": "123456789011",
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/f0ccd832915e6a2c2180dc908ed59a8f",
        "firstObservedAt": datetime(
            2025, 7, 28, 9, 22, 33, 284000, tzinfo=timezone.utc
        ),
        "lastObservedAt": datetime(2026, 11, 18, 18, 51, 43, 2000, tzinfo=timezone.utc),
        "updatedAt": datetime(2026, 11, 18, 18, 51, 43, 2000, tzinfo=timezone.utc),
        "severity": "MEDIUM",
        "status": "ACTIVE",
        "type": "PACKAGE_VULNERABILITY",
        "resources": [
            {
                "type": "AWS_LAMBDA_FUNCTION",
                "partition": "aws",
                "region": "us-west-2",
                "id": "arn:aws:lambda:us-west-2:123456789011:function:function-7:$LATEST",
                "details": {
                    "awsLambdaFunction": {
                        "architectures": ["ARM64"],
                        "codeSha256": "be3de1221397b793838f726b354093afb39875478951",
                        "executionRoleArn": "arn:aws:iam::123456789011:role/function-7-role",
                        "functionName": "function-7",
                        "lastModifiedAt": datetime(
                            2026, 2, 9, 10, 31, 52, 456000, tzinfo=timezone.utc
                        ),
                        "layers": [
                            "arn:aws:lambda:us-west-2:123456789011:layer:layer-1:1"
                        ],
                        "packageType": "ZIP",
                        "runtime": "PYTHON_3_11",
                        "version": "$LATEST",
                    }
                },
            }
        ],
        "fixAvailable": "YES",
        "exploitAvailable": "NO",
        "epss": {"score": 0.0034},
        "inspectorScore": 5.6,
        "inspectorScoreDetails": {
            "adjustedCvss": {
                "scoreSource": "NVD",
                "cvssSource": "NVD",
                "version": "3.1",
                "score": 5.6,
                "scoringVector": "CVSS:3.1/AV:L/AC:H/PR:H/UI:R/S:U/C:H/I:H/A:N",
                "adjustments": [],
            }
        },
        "title": "CVE-2024-35195 - requests",
        "description": "Requests is a HTTP library.",
        "packageVulnerabilityDetails": {
            "vulnerabilityId": "CVE-2024-35195",
            "vulnerablePackages": [
                {
                    "name": "requests",
                    "version": "2.31.0",
                    "epoch": 0,
                    "packageManager": "PYTHON",
                    "fixedInVersion": "2.32.0",
                    "remediation": "Update affected packages to fixed version (or newer).",
                    "filePath": "python/requests-2.31.0.dist-info/METADATA",
                    "sourceLambdaLayerArn": "arn:aws:lambda:us-west-2:123456789011:layer:layer-1:1",
                }
            ],
            "source": "NVD",
            "cvss": [
                {
                    "baseScore": 5.6,
                    "scoringVector": "CVSS:3.1/AV:L/AC:H/PR:H/UI:R/S:U/C:H/I:H/A:N",
                    "version": "3.1",
                    "source": "GITHUB",
                }
            ],
            "relatedVulnerabilities": ["GHSA-9wx4-h78v-vm56"],
            "sourceUrl": "https://nvd.nist.gov/vuln/detail/CVE-2024-35195",
            "vendorSeverity": "medium",
            "vendorCreatedAt": datetime(2024, 5, 10, 14, 24, 24, tzinfo=timezone.utc),
            "vendorUpdatedAt": datetime(2026, 4, 15, 0, 35, 42, tzinfo=timezone.utc),
            "referenceUrls": ["https://nvd.nist.gov/vuln/detail/CVE-2024-35195"],
        },
        "remediation": {"recommendation": {"text": "None Provided"}},
    },
    {
        "awsAccountId": "123456789011",
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/22e2c8c1cae61d4c650a8cd74010de42",
        "firstObservedAt": datetime(
            2026, 11, 18, 5, 26, 55, 717000, tzinfo=timezone.utc
        ),
        "lastObservedAt": datetime(2026, 12, 7, 2, 1, 32, 616000, tzinfo=timezone.utc),
        "updatedAt": datetime(2026, 12, 7, 2, 1, 32, 616000, tzinfo=timezone.utc),
        "severity": "HIGH",
        "status": "SUPPRESSED",
        "type": "PACKAGE_VULNERABILITY",
        "resources": [
            {
                "type": "AWS_ECR_CONTAINER_IMAGE",
                "partition": "aws",
                "region": "us-west-2",
                "id": "arn:aws:ecr:us-west-2:123456789011:repository/team/service-3/sha256:2f650bfbfe103ad19f67003aa0eb7bc462f8adf2cba98cd1eedc03d08fc8fc2a",
                "details": {
                    "awsEcrContainerImage": {
                        "architecture": "arm64",
                        "imageHash": "sha256:2f650bfbfe103ad19f67003aa0eb7bc462f8adf2cba98cd1eedc03d08fc8fc2a",
                        "imageTags": [],
                        "platform": "UBUNTU_22_04",
                        "pushedAt": datetime(
                            2026, 7, 16, 22, 56, 24, 424000, tzinfo=timezone.utc
                        ),
                        "registry": "123456789011",
                        "repositoryName": "team/service-3",
                    }
                },
            }
        ],
        "fixAvailable": "NO",
        "exploitAvailable": "NO",
        "epss": {"score": 0.0031},
        "inspectorScore": 7.4,
        "inspectorScoreDetails": {
            "adjustedCvss": {
                "scoreSource": "NVD",
                "cvssSource": "NVD",
                "version": "3.1",
                "score": 7.4,
                "scoringVector": "CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N",
                "adjustments": [],
            }
        },
        "title": "CVE-2026-114940 - oracle/jdk",
        "description": "Vulnerability in the Oracle Java SE, Oracle GraalVM for JDK, Oracle GraalVM Enterprise Edition product of Oracle Java SE (component: JSSE).",
        "packageVulnerabilityDetails": {
            "vulnerabilityId": "CVE-2026-114940",
            "vulnerablePackages": [
                {
                    "name": "oracle/jdk",
                    "version": "17.0.19",
                    "epoch": 0,
                    "packageManager": "GENERIC",
                    "fixedInVersion": "NotAvailable",
                    "filePath": "/opt/java/dep/dep",
                    "sourceLayerHash": "sha256:6b0cdd6de4cfdb8cf78d5c54b3c3d0fbbde5c7f819e24f9ee23735a023d8d0bf",
                }
            ],
            "source": "NVD",
            "cvss": [
                {
                    "baseScore": 7.4,
                    "scoringVector": "CVSS:3.1/AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N",
                    "version": "3.1",
                    "source": "MITRE",
                }
            ],
            "relatedVulnerabilities": [],
            "sourceUrl": "https://nvd.nist.gov/vuln/detail/CVE-2026-114940",
            "vendorSeverity": "high",
            "vendorCreatedAt": datetime(2026, 10, 22, 4, 13, 3, tzinfo=timezone.utc),
            "vendorUpdatedAt": datetime(2026, 11, 19, 21, 17, 42, tzinfo=timezone.utc),
            "referenceUrls": ["https://nvd.nist.gov/vuln/detail/CVE-2026-114940"],
        },
        "remediation": {"recommendation": {"text": "None Provided"}},
    },
    {
        "awsAccountId": "123456789011",
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/913662a56ab67902d5d226fb289a02b9",
        "firstObservedAt": datetime(
            2026, 11, 3, 12, 25, 1, 965000, tzinfo=timezone.utc
        ),
        "lastObservedAt": datetime(
            2026, 11, 27, 23, 48, 26, 678000, tzinfo=timezone.utc
        ),
        "updatedAt": datetime(2026, 11, 27, 23, 48, 26, 678000, tzinfo=timezone.utc),
        "severity": "UNTRIAGED",
        "status": "ACTIVE",
        "type": "PACKAGE_VULNERABILITY",
        "resources": [
            {
                "type": "AWS_ECR_CONTAINER_IMAGE",
                "partition": "aws",
                "region": "us-west-2",
                "id": "arn:aws:ecr:us-west-2:123456789011:repository/team/service-3/sha256:0c839f942cc50ef6a3ca0094d5548bfb0aad842f14a6bd83af13624d90f281d9",
                "details": {
                    "awsEcrContainerImage": {
                        "architecture": "arm64",
                        "imageHash": "sha256:0c839f942cc50ef6a3ca0094d5548bfb0aad842f14a6bd83af13624d90f281d9",
                        "imageTags": [],
                        "platform": "UBUNTU_22_04",
                        "pushedAt": datetime(
                            2026, 7, 17, 21, 14, 40, 110000, tzinfo=timezone.utc
                        ),
                        "registry": "123456789011",
                        "repositoryName": "team/service-3",
                    }
                },
            }
        ],
        "fixAvailable": "YES",
        "exploitAvailable": "NO",
        "title": "USN-8945-1 - liblzma5, xz-utils",
        "description": "It was discovered that XZ Utils incorrectly handled certain memory allocation failures when reinitializing decoders for specific compressed file formats.",
        "packageVulnerabilityDetails": {
            "vulnerabilityId": "USN-8945-1",
            "vulnerablePackages": [
                {
                    "name": "liblzma5",
                    "version": "5.2.5",
                    "epoch": 0,
                    "release": "2ubuntu1.1",
                    "arch": "ARM64",
                    "packageManager": "OS",
                    "fixedInVersion": "0:5.2.5-2ubuntu1.2",
                    "remediation": "Update affected packages to fixed version (or newer).",
                    "sourceLayerHash": "sha256:e8297fcb434799a36fe6c5cb0290d28f03be54c6b7028c65af55cc6c05aaba53",
                },
                {
                    "name": "xz-utils",
                    "version": "5.2.5",
                    "epoch": 0,
                    "release": "2ubuntu1.1",
                    "arch": "ARM64",
                    "packageManager": "OS",
                    "fixedInVersion": "0:5.2.5-2ubuntu1.2",
                    "remediation": "Update affected packages to fixed version (or newer).",
                    "sourceLayerHash": "sha256:e8297fcb434799a36fe6c5cb0290d28f03be54c6b7028c65af55cc6c05aaba53",
                },
            ],
            "source": "USN",
            "cvss": [],
            "relatedVulnerabilities": [],
            "sourceUrl": "https://usn.ubuntu.com/8945-1",
            "vendorSeverity": "untriaged",
            "vendorCreatedAt": datetime(2026, 10, 20, 17, 45, 10, tzinfo=timezone.utc),
            "referenceUrls": ["https://usn.ubuntu.com/8945-1"],
        },
        "remediation": {"recommendation": {"text": "None Provided"}},
    },
    {
        "awsAccountId": "123456789011",
        "findingArn": "arn:aws:inspector2:us-west-2:123456789011:finding/ebaf0735efeac1b12466bbc85e09d9ef",
        "firstObservedAt": datetime(
            2026, 12, 10, 19, 5, 13, 144000, tzinfo=timezone.utc
        ),
        "lastObservedAt": datetime(
            2026, 12, 10, 19, 5, 13, 144000, tzinfo=timezone.utc
        ),
        "updatedAt": datetime(2026, 12, 10, 19, 5, 13, 144000, tzinfo=timezone.utc),
        "severity": "INFORMATIONAL",
        "status": "ACTIVE",
        "type": "NETWORK_REACHABILITY",
        "resources": [
            {
                "type": "AWS_EC2_INSTANCE",
                "partition": "aws",
                "region": "us-west-2",
                "id": "i-0000000000000000d",
                "details": {
                    "awsEc2Instance": {
                        "imageId": "ami-0000000000000000b",
                        "ipV4Addresses": ["10.0.0.20"],
                        "ipV6Addresses": [],
                        "launchedAt": datetime(
                            2026, 11, 30, 18, 49, 39, tzinfo=timezone.utc
                        ),
                        "platform": "AMAZON_LINUX_2023",
                        "subnetId": "subnet-00000000000000007",
                        "type": "m5.8xlarge",
                        "vpcId": "vpc-00000000000000004",
                        "iamInstanceProfileArn": "arn:aws:iam::123456789011:instance-profile/app-8",
                        "keyName": "app-key",
                    }
                },
            }
        ],
        "networkReachabilityDetails": {
            "networkPath": {
                "steps": [
                    {
                        "componentId": "igw-00000000000000003",
                        "componentType": "AWS::EC2::InternetGateway",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:internet-gateway/igw-00000000000000003",
                    },
                    {
                        "componentId": "acl-00000000000000003",
                        "componentType": "AWS::EC2::NetworkAcl",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:network-acl/acl-00000000000000003",
                    },
                    {
                        "componentId": "sg-00000000000000003",
                        "componentType": "AWS::EC2::SecurityGroup",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:security-group/sg-00000000000000003",
                    },
                    {
                        "componentId": "eni-00000000000000005",
                        "componentType": "AWS::EC2::NetworkInterface",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:network-interface/eni-00000000000000005",
                    },
                    {
                        "componentId": "arn:aws:elasticloadbalancing:us-west-2:123456789011:loadbalancer/net/load-balancer-1/948e922460ded069",
                        "componentType": "AWS::ElasticLoadBalancingV2::LoadBalancer",
                        "componentArn": "arn:aws:elasticloadbalancing:us-west-2:123456789011:loadbalancer/net/load-balancer-1/948e922460ded069",
                    },
                    {
                        "componentId": "eni-00000000000000005",
                        "componentType": "AWS::EC2::NetworkInterface",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:network-interface/eni-00000000000000005",
                    },
                    {
                        "componentId": "sg-00000000000000003",
                        "componentType": "AWS::EC2::SecurityGroup",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:security-group/sg-00000000000000003",
                    },
                    {
                        "componentId": "acl-00000000000000003",
                        "componentType": "AWS::EC2::NetworkAcl",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:network-acl/acl-00000000000000003",
                    },
                    {
                        "componentId": "rtb-00000000000000001",
                        "componentType": "AWS::EC2::RouteTable",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:route-table/rtb-00000000000000001",
                    },
                    {
                        "componentId": "acl-00000000000000003",
                        "componentType": "AWS::EC2::NetworkAcl",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:network-acl/acl-00000000000000003",
                    },
                    {
                        "componentId": "sg-00000000000000004",
                        "componentType": "AWS::EC2::SecurityGroup",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:security-group/sg-00000000000000004",
                    },
                    {
                        "componentId": "eni-00000000000000006",
                        "componentType": "AWS::EC2::NetworkInterface",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:network-interface/eni-00000000000000006",
                    },
                    {
                        "componentId": "arn:aws:elasticloadbalancing:us-west-2:123456789011:loadbalancer/app/load-balancer-2/839f0d763be745ec",
                        "componentType": "AWS::ElasticLoadBalancingV2::LoadBalancer",
                        "componentArn": "arn:aws:elasticloadbalancing:us-west-2:123456789011:loadbalancer/app/load-balancer-2/839f0d763be745ec",
                    },
                    {
                        "componentId": "eni-00000000000000006",
                        "componentType": "AWS::EC2::NetworkInterface",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:network-interface/eni-00000000000000006",
                    },
                    {
                        "componentId": "sg-00000000000000005",
                        "componentType": "AWS::EC2::SecurityGroup",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:security-group/sg-00000000000000005",
                    },
                    {
                        "componentId": "sg-00000000000000006",
                        "componentType": "AWS::EC2::SecurityGroup",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:security-group/sg-00000000000000006",
                    },
                    {
                        "componentId": "eni-00000000000000007",
                        "componentType": "AWS::EC2::NetworkInterface",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:network-interface/eni-00000000000000007",
                    },
                    {
                        "componentId": "i-0000000000000000d",
                        "componentType": "AWS::EC2::Instance",
                        "componentArn": "arn:aws:ec2:us-west-2:123456789011:instance/i-0000000000000000d",
                    },
                ]
            },
            "openPortRange": {"begin": 32798, "end": 32798},
            "protocol": "TCP",
        },
        "title": "Port 32798 is reachable from an Internet Gateway - TCP",
        "description": "On the instance i-0000000000000000d, the port range 32798-32798 is reachable from the InternetGateway igw-00000000000000003 from an attached ENI eni-00000000000000007.",
        "remediation": {
            "recommendation": {
                "text": "You can restrict access to your instance by modifying the Security Groups or ACLs in the network path."
            }
        },
    },
]
