"""
Copyright (c) 2026, Jairus Martin.

Distributed under the terms of the MIT License.

The full license is in the file LICENSE.text, distributed with this software.
"""

from __future__ import annotations

import argparse
import json
import sys
from lxml import etree
from lxml.html import parse
from web.components import html

# Escape
escape = json.dumps


def is_writable_member(Node: type[html.Tag], attr: str) -> bool:
    """Whether an attribute is a member writable from enaml"""
    if (member := Node.members().get(attr)) and (metadata := member.metadata):
        return metadata.get("d_member") and metadata.get("d_writable")
    return False


def is_empty_element(elem: etree.Element_) -> bool:
    """Whether an element is blank and requires a pass statement"""
    return not elem.text and not elem.tail and not elem.attrib and len(elem) == 0


def generate_source(doc: etree.Element_, name: str = "Page", indent: int = 4):
    nodes_by_tag = {Node().tag: Node for Node in html.Tag.__subclasses__()}
    tags_needed = {
        f"{node.tag}"
        for node in doc.iter()
        if isinstance(node, etree.Element)  # type: ignore
        if not isinstance(node, etree._Comment)
    }

    # Generate import statements
    nodes_to_import = [
        Node.__name__ for it in tags_needed if (Node := nodes_by_tag.get(it))
    ]
    custom_tags = [tag for tag in tags_needed if tag not in nodes_by_tag]
    custom_tags.sort()

    if custom_tags:
        if "Tag" not in nodes_to_import:
            nodes_to_import.append("Tag")
        yield "from atom.api import set_default"

    nodes_to_import.sort()
    yield "from web.components.api import ("
    for node in nodes_to_import:
        yield f"{' '*indent}{node},"
    yield ")"
    yield ""

    # Create declarations for custom nodes
    for custom_tag in custom_tags:
        CustomNode = type(custom_tag.capitalize(), (html.Tag,), {})
        nodes_by_tag[custom_tag] = CustomNode
        yield f"class {custom_tag.capitalize()}(Tag):"
        yield f'    tag = set_default("{custom_tag}")'

    yield ""

    col = 0
    for event, elem in etree.iterwalk(doc, events=("start", "end", "comment")):
        if event == "start":
            Node = nodes_by_tag[elem.tag]

            if col == 0:
                yield f"enamldef {name}({Node.__name__}):"
            else:
                yield f"{' '*col}{Node.__name__}:"
            col += indent
            prefix = " " * col

            # Node with no children or attrs must have a pass statement
            if is_empty_element(elem):
                yield f"{prefix}pass"
                continue

            if elem.text and (text := elem.text.strip()):
                if "\n" in text:
                    yield f'{prefix}text = """{text}"""'
                else:
                    yield f"{prefix}text = {escape(text)}"

            attrs = {}
            for k, v in elem.attrib.items():
                if k == "class":
                    yield f'{prefix}cls = "{v}"'
                elif is_writable_member(Node, k):
                    yield f'{prefix}{k} = "{v}"'
                else:
                    attrs[k] = v
            if attrs:
                yield f"{prefix}attrs = {attrs}"

            if elem.tail and (tail := elem.tail.strip()):
                if "\n" in tail:
                    yield f'{prefix}tail = """{tail}"""'
                else:
                    yield f"{prefix}tail = {escape(tail)}"

        elif event == "end":
            col -= indent
        elif event == "comment":
            for line in elem.text.split("\n"):
                yield f"{' '*col}#  {line.strip()}"

    yield ""


def main():
    """Converts html to enaml web nodes"""
    parser = argparse.ArgumentParser(
        description="converts an html file into an enaml-web view"
    )
    parser.add_argument("src", nargs="?", default="", help="input html file")
    parser.add_argument("dst", nargs="?", default="", help="output enaml file")
    args = parser.parse_args()
    doc = parse(args.src if args.src else sys.stdin.buffer)
    source = generate_source(doc.getroot())
    if args.dst:
        with open(args.dst, "w") as f:
            for line in source:
                f.write(line)
                f.write("\n")
    else:
        for line in source:
            print(line)


if __name__ == "__main__":
    main()
