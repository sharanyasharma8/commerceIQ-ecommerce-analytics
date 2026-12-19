#!/usr/bin/env python3
"""CLI entry point for the CommerceIQ Cloud Storage landing workflow."""

from commerceiq.data_access.gcs_landing import main


if __name__ == "__main__":
    raise SystemExit(main())
