"""A setuptools based setup module.

See:
https://packaging.python.org/en/latest/distributing.html
https://github.com/grodansparadis/pyvscphelper
"""

# Always prefer setuptools over distutils
from setuptools import setup, find_packages
# To use a consistent encoding
from codecs import open
from os import path

here = path.abspath(path.dirname(__file__))

# Get the long description from the README file
with open(path.join(here, 'README.md'), encoding='utf-8') as f:
    long_description = f.read()

setup(
    name='pyvscphelper',

    # Versions should comply with PEP440.  For a discussion on single-sourcing
    # the version across setup.py and the project code, see
    # https://packaging.python.org/en/latest/single_source_version.html
    #use_scm_version=True,
    #setup_requires=["setuptools_scm"],
    version='0.1.0',

    description='Official VSCP helper Python package',
    long_description=long_description,
    long_description_content_type="text/markdown",

    url="https://github.com/grodansparadis/pyvscphelper",

    # Author details
    author='Ake Hedman, Grodans Paradis AB',
    author_email='akhe@grodansparadis.com',

    # Choose your license
    license='MIT',

    # See https://pypi.python.org/pypi?%3Aaction=list_classifiers
    classifiers=[
        'Development Status :: 4 - Beta',
        'Intended Audience :: Developers',
        'Topic :: Software Development :: Libraries',
        'Topic :: System :: Hardware',
        'Topic :: Home Automation',
        'License :: OSI Approved :: MIT License',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3 :: Only',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Programming Language :: Python :: 3.13',
    ],
    keywords='vscp iot m2m automation development',
    project_urls={
        'Documentation': 'https://grodansparadis.github.io/pyvscphelper/',
        'Source': 'https://github.com/grodansparadis/pyvscphelper',
        'Changes': 'https://github.com/grodansparadis/pyvscphelper/blob/main/README_CHANGES.md',
    },
    py_modules=["vscphelper"],
    python_requires='>=3.8',
    # vscphelper.py imports only vscp (pyvscp); the event structures with
    # timestamp_ns came in pyvscp 0.3.16. The helper library itself
    # (libvscphelper) is installed separately.
    install_requires=[
        'pyvscp>=0.3.16',
    ],
    extras_require={
        'dev': ['check-manifest'],
        'test': ['pytest', 'coverage', 'pyvscpclasses', 'pyvscptypes'],
    },
)
