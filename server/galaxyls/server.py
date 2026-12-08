"""Galaxy Tools Language Server implementation"""

from lsprotocol.types import (
    INITIALIZED,
    TEXT_DOCUMENT_CODE_ACTION,
    TEXT_DOCUMENT_COMPLETION,
    TEXT_DOCUMENT_DEFINITION,
    TEXT_DOCUMENT_DID_CLOSE,
    TEXT_DOCUMENT_DID_OPEN,
    TEXT_DOCUMENT_DID_SAVE,
    TEXT_DOCUMENT_DOCUMENT_LINK,
    TEXT_DOCUMENT_DOCUMENT_SYMBOL,
    TEXT_DOCUMENT_FORMATTING,
    TEXT_DOCUMENT_HOVER,
    WORKSPACE_DID_CHANGE_CONFIGURATION,
    CodeAction,
    CodeActionKind,
    CodeActionOptions,
    CodeActionParams,
    CompletionList,
    CompletionOptions,
    CompletionParams,
    ConfigurationItem,
    ConfigurationParams,
    Diagnostic,
    DidChangeConfigurationParams,
    DidCloseTextDocumentParams,
    DidOpenTextDocumentParams,
    DidSaveTextDocumentParams,
    DocumentFormattingParams,
    DocumentLink,
    DocumentLinkParams,
    DocumentSymbol,
    DocumentSymbolParams,
    Hover,
    InitializeParams,
    Location,
    LogMessageParams,
    MessageType,
    PublishDiagnosticsParams,
    ShowMessageParams,
    TextDocumentIdentifier,
    TextDocumentPositionParams,
    TextEdit,
)
from pygls.lsp.server import LanguageServer
from pygls.workspace import TextDocument

from galaxyls.config import CompletionMode, GalaxyToolsConfiguration
from galaxyls.constants import Commands
from galaxyls.services.background import LatestOnlyWorker
from galaxyls.services.language import GalaxyToolLanguageService
from galaxyls.services.validation import DocumentValidator
from galaxyls.services.xml.cache import XmlDocumentCache
from galaxyls.services.xml.document import XmlDocument
from galaxyls.services.xml.parser import XmlDocumentParser
from galaxyls.types import (
    AutoCloseTagResult,
    GeneratedExpandedDocument,
    GeneratedSnippetResult,
    ParamReferencesResult,
    ReplaceTextRangeResult,
    TestSuiteInfoResult,
    WorkspaceEditResult,
)
from galaxyls.utils import convert_to
from galaxyls.version import GLS_VERSION

GLS_NAME = "galaxy-tools-language-server"


class GalaxyToolsLanguageServer(LanguageServer):
    """Galaxy Tools Language Server."""

    def __init__(self) -> None:
        super().__init__(name=GLS_NAME, version=GLS_VERSION)
        self.service = GalaxyToolLanguageService()
        self.configuration: GalaxyToolsConfiguration = GalaxyToolsConfiguration()
        self.validation_worker = LatestOnlyWorker(name="galaxyls-validation")
        self.xml_documents = XmlDocumentCache()


language_server = GalaxyToolsLanguageServer()


async def _load_client_config_async(server: GalaxyToolsLanguageServer) -> None:
    """Loads the client configuration from user or workspace settings and updates
    the language server configuration.

    Args:
        server (GalaxyToolsLanguageServer): The language server instance.
    """
    try:
        config = await server.workspace_configuration_async(
            ConfigurationParams(items=[ConfigurationItem(section="galaxyTools")])
        )
        if config and config[0]:
            server.configuration = convert_to(config[0], GalaxyToolsConfiguration)
    except BaseException as err:
        server.window_log_message(LogMessageParams(type=MessageType.Error, message=f"Error loading configuration: {err}"))
        server.window_show_message(
            ShowMessageParams(type=MessageType.Error, message="Error loading configuration. Using default settings.")
        )


@language_server.feature(INITIALIZED)
async def initialized(server: GalaxyToolsLanguageServer, params: InitializeParams) -> None:
    """Loads the client configuration after initialization."""
    await _load_client_config_async(server)
    server.service.set_workspace(server.workspace)


@language_server.feature(WORKSPACE_DID_CHANGE_CONFIGURATION)
async def did_change_configuration(server: GalaxyToolsLanguageServer, params: DidChangeConfigurationParams) -> None:
    """Loads the client configuration after a change."""
    await _load_client_config_async(server)
    server.window_show_message(ShowMessageParams(type=MessageType.Info, message="Settings updated"))


@language_server.feature(TEXT_DOCUMENT_COMPLETION, CompletionOptions(trigger_characters=["<", " "]))
def completions(server: GalaxyToolsLanguageServer, params: CompletionParams) -> CompletionList | None:
    """Returns completion items depending on the current document context."""
    if server.configuration.completion.mode == CompletionMode.DISABLED:
        return None
    document = _get_valid_document(server, params.text_document.uri)
    if document:
        xml_document = _get_xml_document(server, document)
        return server.service.get_completion(xml_document, params, server.configuration.completion.mode)
    return None


@language_server.feature(TEXT_DOCUMENT_HOVER)
def hover(server: GalaxyToolsLanguageServer, params: TextDocumentPositionParams) -> Hover | None:
    """Displays Markdown documentation for the element under the cursor."""
    document = _get_valid_document(server, params.text_document.uri)
    if document:
        xml_document = _get_xml_document(server, document)
        return server.service.get_documentation(xml_document, params.position)
    return None


@language_server.feature(TEXT_DOCUMENT_FORMATTING)
def formatting(server: GalaxyToolsLanguageServer, params: DocumentFormattingParams) -> list[TextEdit] | None:
    """Formats the whole document using the provided parameters"""
    document = _get_valid_document(server, params.text_document.uri)
    if document:
        content = document.source
        return server.service.format_document(content, params)
    return None


@language_server.feature(TEXT_DOCUMENT_DID_OPEN)
async def did_open(server: GalaxyToolsLanguageServer, params: DidOpenTextDocumentParams) -> None:
    """Occurs when a new xml document is open."""
    document = server.workspace.get_text_document(params.text_document.uri)
    if not DocumentValidator.is_empty_document(document):
        await _validate(server, params.text_document.uri)


@language_server.feature(TEXT_DOCUMENT_DID_SAVE)
async def did_save(server: GalaxyToolsLanguageServer, params: DidSaveTextDocumentParams) -> None:
    """Occurs when the xml document is saved to disk."""
    server.xml_documents.remove(params.text_document.uri)
    await _validate(server, params.text_document.uri)


@language_server.feature(TEXT_DOCUMENT_DID_CLOSE)
def did_close(server: GalaxyToolsLanguageServer, params: DidCloseTextDocumentParams) -> None:
    """Occurs when the xml document is closed."""
    server.xml_documents.remove(params.text_document.uri)
    server.validation_worker.cancel(params.text_document.uri)
    server.text_document_publish_diagnostics(PublishDiagnosticsParams(uri=params.text_document.uri, diagnostics=[]))


@language_server.feature(TEXT_DOCUMENT_DEFINITION)
def definition(server: GalaxyToolsLanguageServer, params: TextDocumentPositionParams) -> list[Location] | None:
    """Provides the location of a symbol definition."""
    document = _get_valid_document(server, params.text_document.uri)
    if document:
        xml_document = _get_xml_document(server, document)
        return server.service.go_to_definition(xml_document, params.position)
    return None


@language_server.feature(TEXT_DOCUMENT_DOCUMENT_LINK)
def document_link(server: GalaxyToolsLanguageServer, params: DocumentLinkParams) -> list[DocumentLink]:
    document = _get_valid_document(server, params.text_document.uri)
    if document:
        xml_document = _get_xml_document(server, document)
        return server.service.link_provider.get_document_links(xml_document)
    return []


@language_server.feature(
    TEXT_DOCUMENT_CODE_ACTION,
    CodeActionOptions(
        code_action_kinds=[
            CodeActionKind.RefactorExtract,
        ],
    ),
)
def process_code_actions(server: GalaxyToolsLanguageServer, params: CodeActionParams) -> list[CodeAction] | None:
    document = _get_valid_document(server, params.text_document.uri)
    if document is None:
        return None
    xml_document = _get_xml_document(server, document)
    return server.service.get_available_refactoring_actions(xml_document, params)


@language_server.feature(TEXT_DOCUMENT_DOCUMENT_SYMBOL)
def document_symbol(server: GalaxyToolsLanguageServer, params: DocumentSymbolParams) -> list[DocumentSymbol] | None:
    """Returns a list of symbols defined in the document."""
    document = _get_valid_document(server, params.text_document.uri)
    if document:
        xml_document = _get_xml_document(server, document)
        return server.service.symbols_provider.get_document_symbols(xml_document)
    return None


@language_server.command(Commands.AUTO_CLOSE_TAGS)
def auto_close_tag(server: GalaxyToolsLanguageServer, params: TextDocumentPositionParams) -> AutoCloseTagResult | None:
    """Responds to a close tag request to close the currently opened node."""
    if server.configuration.completion.auto_close_tags:
        document = _get_valid_document(server, params.text_document.uri)
        if document:
            xml_document = _get_xml_document(server, document)
            return server.service.get_auto_close_tag(xml_document, params.position)
    return None


@language_server.command(Commands.GENERATE_TESTS)
async def cmd_generate_test(
    server: GalaxyToolsLanguageServer, params: TextDocumentIdentifier
) -> GeneratedSnippetResult | None:
    """Generates some test snippets based on the inputs and outputs of the document."""
    document = _get_valid_document(server, params.uri)
    if document:
        return server.service.generate_tests(document)
    return None


@language_server.command(Commands.UPDATE_TESTS_PROFILE)
async def cmd_update_test_profile(
    server: GalaxyToolsLanguageServer, params: TextDocumentIdentifier
) -> WorkspaceEditResult | None:
    """Updates the test cases to be compatible with the 24.2 profile validation."""
    document = _get_valid_document(server, params.uri)
    if document:
        return server.service.update_tests_profile(document)
    return None


@language_server.command(Commands.GENERATE_COMMAND)
async def cmd_generate_command(
    server: GalaxyToolsLanguageServer, params: TextDocumentIdentifier
) -> GeneratedSnippetResult | None:
    """Generates a boilerplate Cheetah code snippet based on the inputs and outputs of the document."""
    document = _get_valid_document(server, params.uri)
    if document:
        return server.service.generate_command(document)
    return None


@language_server.command(Commands.SORT_SINGLE_PARAM_ATTRS)
def sort_single_param_attrs_command(
    server: GalaxyToolsLanguageServer, params: TextDocumentPositionParams
) -> ReplaceTextRangeResult | None:
    """Sorts the attributes of the param element under the cursor."""
    document = _get_valid_document(server, params.text_document.uri)
    if document:
        xml_document = _get_xml_document(server, document)
        return server.service.sort_single_param_attrs(xml_document, params.position)
    return None


@language_server.command(Commands.SORT_DOCUMENT_PARAMS_ATTRS)
def sort_document_params_attrs_command(
    server: GalaxyToolsLanguageServer, params: TextDocumentIdentifier
) -> list[ReplaceTextRangeResult] | None:
    """Sorts the attributes of all the param elements contained in the document."""
    document = _get_valid_document(server, params.uri)
    if document:
        xml_document = _get_xml_document(server, document)
        return server.service.sort_document_param_attributes(xml_document)
    return None


@language_server.command(Commands.GENERATE_EXPANDED_DOCUMENT)
def generate_expanded_command(server: GalaxyToolsLanguageServer, params: TextDocumentIdentifier) -> GeneratedExpandedDocument:
    """Generates a expanded version (with all macros replaced) of the tool document."""
    document = server.workspace.get_text_document(params.uri)
    if document and DocumentValidator.is_tool_document(document):
        return server.service.macro_expander.generate_expanded_from(document.path)
    return GeneratedExpandedDocument(errorMessage=f"The document {document.filename} is not a valid Galaxy Tool wrapper.")


@language_server.command(Commands.DISCOVER_TESTS_IN_WORKSPACE)
def discover_tests_in_workspace_command(
    server: GalaxyToolsLanguageServer,
) -> list[TestSuiteInfoResult]:
    """Returns a list of test suites, one for each tool file in the workspace."""
    return server.service.test_discovery_service.discover_tests_in_workspace(server.workspace)


@language_server.command(Commands.DISCOVER_TESTS_IN_DOCUMENT)
def discover_tests_in_document_command(
    server: GalaxyToolsLanguageServer, params: TextDocumentIdentifier
) -> TestSuiteInfoResult | None:
    """Returns a test suite containing all tests for a particular XML tool document."""
    document = _get_valid_document(server, params.uri)
    if document:
        xml_document = _get_xml_document(server, document)
        return server.service.test_discovery_service.discover_tests_in_document(xml_document)
    return None


@language_server.command(Commands.INSERT_PARAM_REFERENCE)
async def cmd_insert_param_reference(
    server: GalaxyToolsLanguageServer, params: TextDocumentIdentifier
) -> ParamReferencesResult | None:
    """Provides a list of possible parameter references to be inserted in the command section of the document."""
    document = _get_valid_document(server, params.uri)
    if document:
        xml_document = _get_xml_document(server, document)
        return server.service.param_references_provider.get_param_command_references(xml_document)
    return None


@language_server.command(Commands.INSERT_PARAM_FILTER_REFERENCE)
async def cmd_insert_param_filter_reference(
    server: GalaxyToolsLanguageServer, params: TextDocumentIdentifier
) -> ParamReferencesResult | None:
    """Provides a list of possible parameter references to be inserted as output filters."""
    document = _get_valid_document(server, params.uri)
    if document:
        xml_document = _get_xml_document(server, document)
        return server.service.param_references_provider.get_param_filter_references(xml_document)
    return None


async def _validate(server: GalaxyToolsLanguageServer, uri: str) -> None:
    """Validates the Galaxy tool and reports any problem found.

    Validation can take seconds (Galaxy's linter), so it runs in the background and other
    requests are answered meanwhile. If the document is validated again or closed before
    this validation finishes, its result is dropped."""
    document = _get_valid_document(server, uri)
    if document is None:
        server.validation_worker.cancel(uri)
        server.text_document_publish_diagnostics(PublishDiagnosticsParams(uri=uri, diagnostics=[]))
        return
    # The workspace document changes with every edit, so the background job gets its own copy.
    snapshot = TextDocument(uri, source=document.source, version=document.version, position_codec=document.position_codec)
    try:
        diagnostics = await server.validation_worker.run(uri, lambda: _get_diagnostics(server, snapshot))
    except Exception as e:
        server.window_log_message(LogMessageParams(type=MessageType.Error, message=f"Error validating document: {e}"))
        diagnostics = []
    if diagnostics is not None:
        server.text_document_publish_diagnostics(PublishDiagnosticsParams(uri=uri, diagnostics=diagnostics))


def _get_diagnostics(server: GalaxyToolsLanguageServer, document: TextDocument) -> list[Diagnostic]:
    """Runs in the background: must not use the workspace, the parsed documents cache or send messages to the client."""
    return server.service.get_diagnostics(XmlDocumentParser().parse(document))


def _get_valid_document(server: GalaxyToolsLanguageServer, uri: str) -> TextDocument | None:
    document = server.workspace.get_text_document(uri)
    if _is_document_supported(document):
        return document
    return None


def _get_xml_document(server: GalaxyToolsLanguageServer, document: TextDocument) -> XmlDocument:
    """Returns the parsed document, parsing it only if this version wasn't parsed yet."""
    return server.xml_documents.get(document)


def _is_document_supported(document: TextDocument) -> bool:
    """Returns True if the given document is supported by the server."""
    if not document.uri.lower().endswith(".xml"):
        return False
    return DocumentValidator.has_valid_root(document)
