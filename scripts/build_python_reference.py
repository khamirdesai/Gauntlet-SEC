"""Extract the unmodified new-file module from the archived T02 reference patch."""
import ast
import hashlib
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'tasks_out/final-v4/t02a-click/solution/reference.patch'

def main():
    patch = (ROOT / SOURCE).read_text()
    chunk = patch.split('diff --git a/src/click/templating.py b/src/click/templating.py\n', 1)[1].split('\ndiff --git', 1)[0]
    source = '\n'.join(line[1:] for line in chunk.splitlines() if line.startswith('+') and not line.startswith('+++')) + '\n'
    tree = ast.parse(source)
    assert {'render_template', 'template_fields', 'TemplateError'} <= {node.name for node in tree.body if hasattr(node, 'name')}
    out = ROOT / 'docs/prototype/python'; out.mkdir(exist_ok=True)
    path = out / 'templating_reference.py.txt'; path.write_text(source)
    (out / 'reference.json').write_text(json.dumps({'file':path.name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
        'source':SOURCE,'patch_sha256':hashlib.sha256((ROOT / SOURCE).read_bytes()).hexdigest(),
        'scope':'Exact added templating.py module from archived reference A; Click integration and full Harbor suites are not executed in the browser.'},indent=2)+'\n')
    print('Extracted and parsed archived Python reference module.')

if __name__ == '__main__': main()
