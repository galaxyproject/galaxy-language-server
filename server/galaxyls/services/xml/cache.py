"""Keeps parsed documents so requests for the same document version don't parse it again."""

from pygls.workspace import TextDocument

from .document import XmlDocument
from .parser import XmlDocumentParser


class XmlDocumentCache:
    """Keeps the parsed XmlDocument of each open document, for its current version.

    While typing, the editor sends several requests (completion, code actions, symbols...)
    for each version of the document, and parsing is most of the time they take.

    A cached XmlDocument refers to the workspace TextDocument, which changes with every
    edit, so an entry is only valid while that document still has the version it was
    parsed at. Use the cache only from the event loop, never from a background job.
    """

    def __init__(self) -> None:
        self._entries: dict[str, tuple[TextDocument, int, XmlDocument]] = {}

    def get(self, document: TextDocument) -> XmlDocument:
        """Returns the parsed document, parsing it only if this version wasn't parsed yet."""
        version = document.version
        if version is None:  # Not open in the editor: the contents come from disk and may change at any time.
            return XmlDocumentParser().parse(document)
        entry = self._entries.get(document.uri)
        if entry is not None and entry[0] is document and entry[1] == version:
            return entry[2]
        xml_document = XmlDocumentParser().parse(document)
        self._entries[document.uri] = (document, version, xml_document)
        return xml_document

    def remove(self, uri: str) -> None:
        """Drops the parsed document, if any.

        Call it when the document is closed, so the entry doesn't outlive it, and when it
        is saved: the XmlDocument loads some trees lazily from the file on disk, and saving
        doesn't change the document version."""
        self._entries.pop(uri, None)
