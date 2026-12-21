# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
"""
A setuptools based setup module for VeraGridWeb.
"""

from pathlib import Path
from setuptools import setup, find_packages
from VeraGridWeb.__version__ import __VeraGridWeb_VERSION__

description: str = 'VeraGrid Web frontend and multi-backend gateway'


def read_long_description() -> str:
    """
    Read the package long description from the nearest README.

    :return: Package long description.
    """
    src_root: Path = Path(__file__).resolve().parent

    for candidate in (
        src_root / 'README.md',
        src_root.parent / 'README.md',
        src_root.parent.parent / 'README.md',
    ):
        if candidate.exists():
            return candidate.read_text(encoding='utf-8')
        else:
            pass

    return description


long_description: str = read_long_description()
packages: list[str] = find_packages(include=list(['VeraGridWeb', 'VeraGridWeb.*']))

package_data: dict[str, list[str]] = dict({
    'VeraGridWeb': list([
        'static/*',
        'static/css/*',
        'static/js/*',
        'static/vendor/maplibre/*',
        'static/vendor/tabulator/*',
        'static/vendor/joint/*',
    ]),
})

dependencies: list[str] = list([
    "fastapi",
    "uvicorn",
    "httpx",
    "websockets",
])

setup(
    name='VeraGridWeb',
    version=__VeraGridWeb_VERSION__,
    license='MPL2',
    description=description,
    long_description=long_description,
    long_description_content_type='text/markdown',
    url='https://github.com/SanPen/VeraGrid',
    author='Santiago Penate Vera et. Al.',
    author_email='santiago.penate.vera@gmail.com',
    packages=packages,
    package_data=package_data,
    include_package_data=True,
    install_requires=dependencies,
    entry_points={
        'console_scripts': [
            'veragrid-web=VeraGridWeb.run:main',
        ],
    },
)
