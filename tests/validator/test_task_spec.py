"""Task specs reject paths that could escape the repository tree."""
import pytest
from pydantic import ValidationError

from gauntlet.validator.task import TaskSpec

BASE = dict(task_id="t", template_id="T03", variant_id="b", repo="r", base_sha="a" * 40,
            contract_file="pkg/feature.py", bindings={"module": "pkg.feature"}, f2p_tests=["tests/test_feature.py"],
            twin_tests=["test_twin.py"])


def test_valid_spec():
    assert TaskSpec(**BASE).contract_file == "pkg/feature.py"


@pytest.mark.parametrize("field, value", [
    ("f2p_tests", ["../../escape.py"]), ("f2p_tests", ["/abs/test_x.py"]), ("f2p_tests", ["tests\\test_x.py"]),
    ("contract_file", "pkg/../../x.py"), ("twin_tests", ["sub/test_twin.py"]), ("twin_tests", ["twin.py"]),
    ("f2p_tests", ["tests//test_x.py"]),
])
def test_escaping_or_malformed_paths_rejected(field, value):
    with pytest.raises(ValidationError):
        TaskSpec(**{**BASE, field: value})
