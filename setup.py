"""
Setup script for earnings-strangle-analyzer.

For development installation:
    pip install -e .

For production installation:
    pip install .
"""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="earnings-strangle-analyzer",
    version="1.0.0",
    author="Tapan Nayak",
    author_email="nayaktapan37@yahoo.com",
    description="Earnings-based strangle options strategy analyzer",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/Tapanrajnayak/earnings-strangle-analyzer",
    project_urls={
        "Bug Tracker": "https://github.com/Tapanrajnayak/earnings-strangle-analyzer/issues",
        "Source Code": "https://github.com/Tapanrajnayak/earnings-strangle-analyzer",
    },
    packages=["esa"],
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Financial and Insurance Industry",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Office/Business :: Financial :: Investment",
    ],
    python_requires=">=3.9",
    install_requires=[
        "options-core",
        "numpy>=1.20.0",
        "pandas>=1.3.0",
        "scipy>=1.7.0",
        "yfinance>=0.2.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-cov>=3.0.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "esa=cli:main",
        ],
    },
    include_package_data=True,
    zip_safe=False,
)
