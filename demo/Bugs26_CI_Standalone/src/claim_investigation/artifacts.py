"""Read public GitHub file metadata at an exact reported revision."""

import json
import re
from dataclasses import dataclass
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from integration.github import supported_repos

COMMIT_SHA = re.compile(r"[0-9a-f]{40}", re.IGNORECASE)
TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
REPO = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
FILE_PATH = re.compile(r"[A-Za-z0-9_./-]{1,240}")
API_ROOT = "https://api.github.com"
MAX_RESPONSE_BYTES = 1_500_000


class ArtifactUnavailable(ValueError):
    """The requested public file could not be verified."""


@dataclass(frozen=True)
class VerifiedFile:
    revision: str
    reference: str


class PublicGitHubArtifacts:
    def get_file(self, repository: str, version: str, path: str) -> VerifiedFile:
        if (REPO.fullmatch(repository) is None or {".", ".."}.intersection(repository.split("/"))
                or repository.lower() not in supported_repos()):
            raise ArtifactUnavailable("The repository is outside the prototype's supported GitHub repositories.")
        if FILE_PATH.fullmatch(path) is None or {"", ".", ".."}.intersection(path.split("/")):
            raise ArtifactUnavailable("The claim does not specify a regular repository-relative file path.")

        base = f"/repos/{repository}"
        revision = self._resolve(base, version)
        encoded_path = quote(path, safe="/")
        result = self._get_json(f"{base}/contents/{encoded_path}?ref={revision}", "the file at the reported revision")
        if (result.get("type") != "file" or result.get("path") != path
                or any(key in result for key in ("target", "submodule_git_url"))):
            raise ArtifactUnavailable("GitHub did not verify a regular file at the requested path and revision.")
        return VerifiedFile(revision, f"https://github.com/{repository}/blob/{revision}/{encoded_path}")

    def _resolve(self, base: str, version: str) -> str:
        if COMMIT_SHA.fullmatch(version):
            return version.lower()
        if TAG.fullmatch(version) is None:
            raise ArtifactUnavailable("The version must be an exact Git tag or a full commit SHA for this alpha.")

        tag = self._get_json(f"{base}/git/ref/tags/{quote(version, safe='')}", "the exact version tag")
        if tag.get("ref") != f"refs/tags/{version}":
            raise ArtifactUnavailable("GitHub did not return the exact reported tag.")
        kind, sha = self._git_object(tag)
        if kind == "tag":
            annotated = self._get_json(f"{base}/git/tags/{sha}", "the annotated version tag")
            kind, sha = self._git_object(annotated)
        if kind != "commit":
            raise ArtifactUnavailable("The reported tag did not resolve to a commit.")
        return sha

    @staticmethod
    def _git_object(result: dict) -> tuple[str, str]:
        obj = result.get("object")
        if isinstance(obj, dict) and isinstance(obj.get("sha"), str) and COMMIT_SHA.fullmatch(obj["sha"]):
            return obj.get("type"), obj["sha"].lower()
        raise ArtifactUnavailable("GitHub did not return a valid object for the exact version tag.")

    @staticmethod
    def _get_json(endpoint: str, description: str) -> dict:
        request = Request(API_ROOT + endpoint, headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "bugs26-ci-alpha",
        })
        try:
            with urlopen(request, timeout=5) as response:
                data = response.read(MAX_RESPONSE_BYTES + 1)
            if len(data) > MAX_RESPONSE_BYTES:
                raise ArtifactUnavailable(f"The GitHub response for {description} exceeded the alpha size limit.")
            result = json.loads(data)
        except HTTPError as error:
            raise ArtifactUnavailable(f"GitHub could not verify {description} (HTTP {error.code}).") from None
        except (OSError, json.JSONDecodeError, UnicodeError):
            raise ArtifactUnavailable(f"GitHub was unavailable or returned unreadable data for {description}.") from None
        if not isinstance(result, dict):
            raise ArtifactUnavailable(f"GitHub did not return file or revision metadata for {description}.")
        return result
