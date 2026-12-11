from datetime import datetime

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
