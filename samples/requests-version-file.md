## What happened?

`requests.__version__` and the version shown by `pip show requests` disagree in a packaging script, so I checked where
the version string is defined before filing a packaging bug.

## Steps to reproduce

1. Run `pip install requests==2.32.3`.
2. Run `python -c "import requests; print(requests.__version__)"`.

## Expected behavior

It prints 2.32.3.

## Actual behavior

The packaging script reads a different value.

## Environment

Version: v2.32.3

## Evidence

The file `src/requests/__version__.py` exists.
