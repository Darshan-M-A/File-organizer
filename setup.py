"""
Setup script for File Organizer Pro
For creating distributable packages
"""

from setuptools import setup, find_packages
from pathlib import Path

# Read the contents of README file
this_directory = Path(__file__).parent
long_description = (this_directory / "README.md").read_text() if (this_directory / "README.md").exists() else ""

setup(
    name="file-organizer-pro",
    version="1.0.0",
    description="Professional-grade file organization desktop application",
    long_description=long_description,
    long_description_content_type="text/markdown",
    author="File Organizer Pro Team",
    author_email="info@fileorganizerpro.com",
    url="https://github.com/fileorganizerpro/file-organizer-pro",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Intended Audience :: End Users/Desktop",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: System :: Filesystems",
        "Topic :: Desktop Environment :: File Managers",
    ],
    python_requires=">=3.8",
    install_requires=[
        "pillow>=8.0.0",
        "watchdog>=2.0.0",
        "schedule>=1.0.0",
    ],
    extras_require={
        "cloud": [
            "google-api-python-client>=2.0.0",
            "google-auth-httplib2>=0.1.0",
            "google-auth-oauthlib>=0.5.0",
            "boto3>=1.20.0",
            "onedrivesdk>=1.1.8",
        ],
        "dev": [
            "pytest>=6.0.0",
            "pytest-cov>=2.10.0",
            "black>=21.0.0",
            "flake8>=3.8.0",
        ],
    },
    entry_points={
        "console_scripts": [
            "file-organizer-pro=main:main",
        ],
        "gui_scripts": [
            "file-organizer-pro-gui=main:main",
        ],
    },
    include_package_data=True,
    package_data={
        "": ["*.txt", "*.md", "*.json"],
        "config": ["*.json"],
        "gui": ["*.ico", "*.png"],
    },
    zip_safe=False,
    keywords="file organizer desktop gui automation productivity",
)