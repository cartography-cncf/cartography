from __future__ import annotations

_AZURE_DOCKER_PREFIX = "DOCKER|"


def parse_image_uri(raw: str | None) -> tuple[str | None, str | None]:
    """Return ``(image_uri, image_digest)`` extracted from a raw image reference.

    Handles the common forms produced by the different container/function
    providers:

    - ``registry/repo:tag`` — bare tag, no digest.
    - ``registry/repo@sha256:xxx`` — digest pinned, no tag.
    - ``registry/repo:tag@sha256:xxx`` — tag + digest (Lambda's Code.ImageUri
      shape when a tag is used alongside the resolved digest).
    - ``DOCKER|registry/repo:tag`` — Azure App Service's ``linuxFxVersion``
      encoding for container deployments; the prefix is stripped.

    Returns ``(None, None)`` for empty / whitespace-only input. ``image_digest``
    is ``None`` when the reference is not digest-pinned.
    """
    if raw is None:
        return None, None
    uri = raw.strip()
    if not uri:
        return None, None

    if uri.startswith(_AZURE_DOCKER_PREFIX):
        uri = uri[len(_AZURE_DOCKER_PREFIX) :].strip()
        if not uri:
            return None, None

    digest: str | None = None
    if "@" in uri:
        _, _, digest_candidate = uri.rpartition("@")
        digest = digest_candidate or None

    return uri, digest


def image_tag_uri(image_uri: str | None) -> str | None:
    """Return the ``registry/repo:tag`` that a tag reference pulls.

    A reference without a tag pulls ``latest``, so it gets an explicit
    ``:latest``, the form a registry lists its tags in. The name is lowercased
    because a registry host is case-insensitive and a repository name is
    lowercase. Returns ``None`` for an empty or digest-pinned reference, which
    names a digest rather than a tag.
    """
    if not image_uri or "@" in image_uri:
        return None
    name, _, tag = image_uri.rpartition(":")
    # No colon, or the last one separates a registry host from its port.
    if not name or "/" in tag:
        name, tag = image_uri, "latest"
    return f"{name.lower()}:{tag}"
