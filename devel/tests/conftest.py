import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent.parent
TOOL = REPO / 'devel' / 'bin' / 'ncnotebookdevtool'
sys.path.insert( 0, str( REPO / 'devel' / 'pypath' ) )

#With NCNB_TESTS_NO_SKIP=1 (set in CI), skipped tests are failures, so that
#tests are never silently disabled (e.g. by a failed installation):
@pytest.hookimpl( hookwrapper = True )
def pytest_runtest_makereport():
    outcome = yield
    rep = outcome.get_result()
    if rep.skipped and os.environ.get('NCNB_TESTS_NO_SKIP') == '1':
        reason = ( rep.longrepr[2] if isinstance(rep.longrepr, tuple)
                   else rep.longrepr )
        rep.outcome = 'failed'
        rep.longrepr = f'{reason} (a failure with NCNB_TESTS_NO_SKIP=1)'

MINIMAL_TOML = '''
[general]
colab_condacolab = "condacolab<0.2"
colab_conda_extra = ["openssl"]
ncrystal_min_version = "4.2.0"
max_line_length = 40

[[sections]]
key = "basics"
title = "Basics"

[requirements.ncrystal]
pip = ["ncrystal"]
conda = ["ncrystal"]

[requirements.plot]
description = "matplotlib"
pip = ["matplotlib"]
conda = ["matplotlib"]

[requirements.openmc]
description = "OpenMC"
conda = ["openmc"]

[plugins]
Dummy = "ncrystal-plugin-Dummy"
'''

def make_nb( cells ):
    """A notebook (dict) from a list of (cell_type, source)."""
    return { 'cells' : [ { 'cell_type' : ct, 'metadata' : {}, 'source' : src,
                           **( { 'outputs' : [], 'execution_count' : None }
                               if ct == 'code' else {} ) }
                         for ct, src in cells ],
             'metadata' : {}, 'nbformat' : 4, 'nbformat_minor' : 4 }

#The required cell after the settings cell:
INTRO = '## Introduction [intro]\nSome text.'

SETTINGS = ( '# NCrystal notebook settings\n# title: {title}\n'
             '# menutitle: Menu {title}\n'
             '# shortkey: {key}\n# section: basics\n# sort-value: {value}\n'
             '# requires: plot' )

@pytest.fixture
def fakerepo( tmp_path, monkeypatch ):
    """A minimal repository with two notebooks (in canonical form)."""
    ( tmp_path / 'notebook_settings.toml' ).write_text( MINIMAL_TOML )
    shutil.copytree( REPO / 'devel' / 'codcache',
                     tmp_path / 'devel' / 'codcache' )
    nbdir = tmp_path / 'notebooks'
    nbdir.mkdir()
    for value, key in ( (100,'one'), (200,'two') ):
        nb = make_nb( [ ('code', SETTINGS.format( title = f'Notebook {key}',
                                                  key = key, value = value ) ),
                        ('markdown', INTRO),
                        ('code', 'x = NC.load("Al_sg225.ncmat")') ] )
        ( nbdir / f'{key}.ipynb' ).write_text( json.dumps(nb) )
    monkeypatch.setenv( 'NCNOTEBOOKDEVTOOL_REPOROOT', str(tmp_path) )
    import ncnb_devtools.config as cfgmod
    cfgmod._cache[0] = None
    run_tool( 'precommit' )
    return tmp_path

def run_tool( *args, check = True ):
    p = subprocess.run( [sys.executable, str(TOOL), *list(args)],
                        capture_output = True, text = True, check = False,
                        stdin = subprocess.DEVNULL,
                        encoding = 'utf-8',
                        env = dict(os.environ) )
    if check and p.returncode != 0:
        raise RuntimeError( f'Tool failed: {args}\n{p.stdout}\n{p.stderr}' )
    return p
