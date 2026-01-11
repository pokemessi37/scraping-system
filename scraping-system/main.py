#!/usr/bin/env python3
"""
Sistema Industrial de Scraping
Main entry point
"""

import sys
from cli.commands import cli

if __name__ == '__main__':
    sys.exit(cli())