from pygls.workspace import TextDocument

from ....services.xml.document import XmlDocument
from ....services.xml.parser import XmlDocumentParser


def parse(source: str) -> XmlDocument:
    return XmlDocumentParser().parse(TextDocument("file://test.xml", source))


def test_name_searches_return_only_elements() -> None:
    document = parse('<tool><inputs param="1"><param name="a"/><section><param name="b"/></section></inputs></tool>')
    assert document.root
    inputs = document.root.elements[0]

    children = inputs.get_children_with_name("param")
    descendants = inputs.get_recursive_descendants_with_name("param")

    assert [child.get_attribute_value("name") for child in children] == ["a"]
    assert [descendant.get_attribute_value("name") for descendant in descendants] == ["a", "b"]
