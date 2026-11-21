import hashlib
import json
from pathlib import Path
import subprocess
import sys
import pytest
from scripts.run_snapshot_crypto_holdout import load_runner, STUDY, ROOT


def test_corrupted_snapshot_rejected_before_execution(tmp_path):
    source=tmp_path/'frozen_sources/unsafe.py'
    source.parent.mkdir()
    source.write_text('raise AssertionError("must never execute")')
    (tmp_path/'protocol.json').write_text(json.dumps({'source_sha256':{'unsafe.py':'wrong'}}))
    with pytest.raises(RuntimeError,match='snapshot corrupted'):
        load_runner(tmp_path)


def test_snapshot_runner_preserves_original_protocol():
    before=hashlib.sha256((STUDY/'protocol.json').read_bytes()).hexdigest()
    result=subprocess.run([sys.executable,str(ROOT/'scripts/run_snapshot_crypto_holdout.py'),'--freeze-only'],cwd=ROOT,capture_output=True,text=True,check=True)
    actual=json.loads(result.stdout)
    assert actual==json.loads((STUDY/'protocol.json').read_text())
    assert hashlib.sha256((STUDY/'protocol.json').read_bytes()).hexdigest()==before
