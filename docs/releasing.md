# Releasing

Releases are published to PyPI from tags matching the package version (for
example, `v0.1.0`). The release workflow checks that the tag matches
`pyproject.toml` and that its commit is already an ancestor of `main`. It builds
and verifies the source distribution and wheel before publishing them with
PyPI Trusted Publishing; no long-lived PyPI token is used.

## One-time setup

1. In the GitHub repository settings, create an environment named `pypi`.
   No environment secrets are required.
2. If the `parse-rtf` project does not exist on PyPI yet, sign in to the
   `wispsy` PyPI account and add a pending publisher at
   <https://pypi.org/manage/account/publishing/>. Set the owner to `wispsy`,
   repository to `parse-rtf`, workflow filename to `release.yaml`, and
   environment to `pypi`. If the project already exists, configure the same
   trusted publisher in the project's publishing settings instead.

The pending publisher must be configured before the first release tag is
pushed. Otherwise, PyPI cannot authorize the workflow to create the initial
project.

## Publishing

After the release commit is merged to `main` and the trusted publisher is
configured, create and push the matching version tag:

```sh
git tag v0.1.0
git push origin v0.1.0
```

Creating the tag does not start CI. Dispatch the Release workflow on the
protected tag with **publish** left off to qualify artifacts without upload.
For an intentional new PyPI release, dispatch on the protected tag with
**publish** enabled. The checks reject tags that differ from the package
version or commits not contained in `main`. Upload is restricted to the
qualified artifact hashes, and an existing PyPI version is refused.
