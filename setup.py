#!/usr/bin/env python3
"""SearchHarnes setup script."""

from setuptools import setup, find_packages

setup(
    name="searchharnes",
    version="0.1.0",
    packages=find_packages(include=["searchharnes", "searchharnes.*"]),
)
