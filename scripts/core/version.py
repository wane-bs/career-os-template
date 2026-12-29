#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Single Source of Truth for CareerOS Version & Release Metadata.
Provides APP_VERSION and GITHUB_REPO with environment override support.
"""

import os

APP_VERSION: str = "2.2.1"
GITHUB_REPO: str = os.environ.get("CAREER_OS_UPDATE_REPO") or "wane-bs/career-os-template"
