from lsprotocol.types import (
    Position,
    Range,
    TextDocumentContentChangePartial,
    TextDocumentItem,
    VersionedTextDocumentIdentifier,
)
from pygls.workspace import TextDocument, Workspace

from galaxyls.services.xml.cache import XmlDocumentCache

URI = "file:///tool.xml"


def open_document(workspace: Workspace, source: str, version: int = 1) -> TextDocument:
    workspace.put_text_document(TextDocumentItem(uri=URI, language_id="xml", version=version, text=source))
    return workspace.get_text_document(URI)


def insert_text(workspace: Workspace, text: str, version: int) -> None:
    start = Position(line=0, character=len("<tool>"))
    workspace.update_text_document(
        VersionedTextDocumentIdentifier(uri=URI, version=version),
        TextDocumentContentChangePartial(range=Range(start=start, end=start), text=text),
    )


class TestXmlDocumentCacheClass:
    def test_get_parses_each_version_once(self) -> None:
        cache = XmlDocumentCache()
        document = open_document(Workspace(None), "<tool></tool>")

        first = cache.get(document)

        assert cache.get(document) is first

    def test_get_after_an_edit_parses_the_new_contents(self) -> None:
        cache = XmlDocumentCache()
        workspace = Workspace(None)
        document = open_document(workspace, "<tool></tool>")
        before = cache.get(document)

        insert_text(workspace, "<inputs/>", version=2)
        after = cache.get(workspace.get_text_document(URI))

        assert after is not before
        assert after.root is not None
        assert [child.name for child in after.root.elements] == ["inputs"]

    def test_get_after_remove_parses_again(self) -> None:
        cache = XmlDocumentCache()
        document = open_document(Workspace(None), "<tool></tool>")
        before = cache.get(document)

        cache.remove(URI)

        assert cache.get(document) is not before

    def test_get_for_a_reopened_document_parses_again(self) -> None:
        cache = XmlDocumentCache()
        workspace = Workspace(None)
        before = cache.get(open_document(workspace, "<tool></tool>"))
        workspace.remove_text_document(URI)

        reopened = open_document(workspace, "<tool><outputs/></tool>")
        after = cache.get(reopened)

        assert after is not before
        assert after.document is reopened

    def test_get_for_a_document_without_version_always_parses(self) -> None:
        cache = XmlDocumentCache()
        document = TextDocument(URI, "<tool></tool>")

        assert cache.get(document) is not cache.get(document)
