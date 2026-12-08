import pytest
from pygls.workspace import TextDocument

from ....services.xml.document import XmlDocument
from ....services.xml.nodes import XmlElement
from ....services.xml.parser import XmlDocumentParser


def parse(source: str) -> XmlDocument:
    return XmlDocumentParser().parse(TextDocument("file://test.xml", source))


def element_names(nodes) -> list[str | None]:
    return [node.name for node in nodes if isinstance(node, XmlElement)]


def test_add_child_sets_parent_and_keeps_order() -> None:
    parent = XmlElement()
    first = XmlElement()
    second = XmlElement()

    parent.add_child(first)
    parent.add_child(second)

    assert parent.children == [first, second]
    assert first.parent is parent
    assert second.parent is parent


def test_ancestors_start_at_the_document() -> None:
    document = parse("<tool><inputs><param/></inputs></tool>")
    param = document.find_first(lambda node: node.name == "param")
    assert param

    assert param.ancestors[0] is document
    assert element_names(param.ancestors) == ["tool", "inputs"]
    assert document.ancestors == []


def test_iter_tree_visits_nodes_in_document_order() -> None:
    document = parse("<tool><a><b/></a><c/></tool>")

    assert element_names(document.iter_tree()) == ["tool", "a", "b", "c"]


def test_iter_tree_stops_at_maxlevel() -> None:
    document = parse("<tool><a><b/></a><c/></tool>")

    assert list(document.iter_tree(maxlevel=1)) == [document]
    assert element_names(document.iter_tree(maxlevel=3)) == ["tool", "a", "c"]


def test_find_first_returns_first_match_or_none() -> None:
    document = parse('<tool><param name="x"/><param name="y"/></tool>')

    found = document.find_first(lambda node: node.name == "param")

    assert isinstance(found, XmlElement)
    assert found.get_attribute_value("name") == "x"
    assert document.find_first(lambda node: node.name == "param", maxlevel=2) is None
    assert document.find_first(lambda node: node.name == "missing") is None


def test_parent_cannot_be_assigned_directly() -> None:
    parent = XmlElement()
    child = XmlElement()

    with pytest.raises(AttributeError):
        child.parent = parent  # type: ignore[misc]


def test_name_searches_return_only_elements() -> None:
    document = parse('<tool><inputs param="1"><param name="a"/><section><param name="b"/></section></inputs></tool>')
    assert document.root
    inputs = document.root.elements[0]

    children = inputs.get_children_with_name("param")
    descendants = inputs.get_recursive_descendants_with_name("param")

    assert [child.get_attribute_value("name") for child in children] == ["a"]
    assert [descendant.get_attribute_value("name") for descendant in descendants] == ["a", "b"]
