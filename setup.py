"""Shim so older pip/setuptools (no PEP 621 support) can do an editable install.

Metadata of record lives in pyproject.toml; this mirrors the minimum needed.
"""

from setuptools import find_packages, setup

setup(
    name="buying-signal-detection",
    version="0.1.0",
    package_dir={"": "src"},
    packages=find_packages("src"),
    python_requires=">=3.9",
)
