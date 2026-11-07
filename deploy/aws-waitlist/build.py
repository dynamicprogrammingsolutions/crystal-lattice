"""Package reviewed Python source into a local CloudFormation template."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml


class TemplateLoader(yaml.SafeLoader):
    pass


def intrinsic(loader, tag, node):
    key = tag if tag in {"Ref", "Condition"} else "Fn::" + tag
    if isinstance(node, yaml.ScalarNode):
        value = loader.construct_scalar(node)
        if tag == "GetAtt":
            value = value.split(".", 1)
    elif isinstance(node, yaml.SequenceNode):
        value = loader.construct_sequence(node)
    else:
        value = loader.construct_mapping(node)
    return {key: value}


TemplateLoader.add_multi_constructor("!", intrinsic)


def build() -> Path:
    root = Path(__file__).resolve().parent
    template = yaml.load((root / "template.yaml").read_text(), Loader=TemplateLoader)
    code = (root / "waitlist.py").read_text()
    compile(code, "index.py", "exec")
    template["Mappings"]["RuntimeSource"]["Python"]["Code"] = code
    encoded = json.dumps(template, indent=2) + "\n"
    if len(encoded.encode()) > 51200:
        raise SystemExit("Inline template exceeds CloudFormation's 51,200-byte limit.")
    output = root / ".build" / "template.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(encoded)
    print(json.dumps({"sourceSha256": hashlib.sha256(code.encode()).hexdigest(),
                      "templateBytes": len(encoded.encode())}))
    return output


if __name__ == "__main__":
    build()