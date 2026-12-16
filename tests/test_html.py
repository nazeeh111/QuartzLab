from pathlib import Path
import json
import re
import pytest

from quartzlab.server import standalone
from quartzlab.cli import main


def test_interactive_document_is_self_contained(tmp_path):
    page = tmp_path / "scope.html"
    assert main(["html", str(page)]) == 0
    raw = page.read_text()
    assert 'src="/' not in raw and 'href="/' not in raw and 'url("/' not in raw
    assert "data:font/ttf;base64," in raw and "SIL OPEN FONT LICENSE" in raw
    embedded = re.search(r'id="replay-data">([^<]+)</script>', raw)
    result = json.loads(embedded.group(1))
    assert result["frames"][32]["frequency_hz"] is None
    assert result["frames"][48]["frequency_hz"] is not None
    assert "truth" not in result
    with pytest.raises(FileExistsError):
        standalone(page)
