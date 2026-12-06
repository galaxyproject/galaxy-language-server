"use strict";

import {
    ExtensionContext,
    Position,
    Range,
    SnippetString,
    TextDocument,
    TextEditor,
    Uri,
    ViewColumn,
    commands,
    window,
    workspace,
} from "vscode";
import { LanguageClient } from "vscode-languageclient/node";
import { Constants } from "./constants";
import { GalaxyToolsExpandedDocumentContentProvider } from "./providers/contentProvider";
import { AutoCloseTagResult, activateTagClosing } from "./tagClosing";
import { changeUriScheme, cloneRange, getCommands, getErrorMessage } from "./utils";
import { DirectoryTreeItem } from "./views/common";
import { ICommand } from "./interfaces";
import { logger } from "./logger";

export const Commands = {
    AUTO_CLOSE_TAGS: getCommands("completion.autoCloseTags"),
    GENERATE_TESTS: getCommands("generate.tests"),
    UPDATE_TESTS: getCommands("update.tests"),
    GENERATE_COMMAND: getCommands("generate.command"),
    SORT_SINGLE_PARAM_ATTRS: getCommands("sort.singleParamAttributes"),
    SORT_DOCUMENT_PARAMS_ATTRS: getCommands("sort.documentParamsAttributes"),
    DISCOVER_TESTS_IN_WORKSPACE: getCommands("tests.discoverInWorkspace"),
    DISCOVER_TESTS_IN_DOCUMENT: getCommands("tests.discoverInDocument"),
    PLANEMO_OPEN_SETTINGS: getCommands("planemo.openSettings"),
    OPEN_TERMINAL_AT_DIRECTORY_ITEM: getCommands("openTerminalAtDirectory"),
    GENERATE_EXPANDED_DOCUMENT: getCommands("generate.expandedDocument"),
    PREVIEW_EXPANDED_DOCUMENT: getCommands("preview.expandedDocument"),
    INSERT_PARAM_REFERENCE: getCommands("insert.paramReference"),
    INSERT_PARAM_FILTER_REFERENCE: getCommands("insert.paramFilterReference"),
} as const;

interface GeneratedSnippetResult {
    snippet: string;
    position: Position;
    replace_range: Range | null;
    error_message: string;
}
interface WorkspaceEditResult {
    edits: ReplaceTextRangeResult[];
    error_message: string;
}

interface ReplaceTextRangeResult {
    text: string;
    replace_range: Range;
}

interface ParamReferencesResult {
    references: string[];
}

export interface GeneratedExpandedDocument {
    content: string;
    error_message: string;
}

export function setupCommands(client: LanguageClient, context: ExtensionContext) {
    setupAutoCloseTags(client, context);

    const editorCommands: [ICommand, EditorCommandHandler][] = [
        [Commands.GENERATE_TESTS, requestInsertSnippet],
        [Commands.GENERATE_COMMAND, requestInsertSnippet],
        [Commands.UPDATE_TESTS, requestWorkspaceEdits],
        [Commands.SORT_SINGLE_PARAM_ATTRS, requestSortSingleParamAttrs],
        [Commands.SORT_DOCUMENT_PARAMS_ATTRS, requestSortDocumentParamsAttrs],
        [Commands.INSERT_PARAM_REFERENCE, pickParamReferenceToInsert],
        [Commands.INSERT_PARAM_FILTER_REFERENCE, pickParamReferenceToInsert],
    ];
    for (const [command, handler] of editorCommands) {
        context.subscriptions.push(
            commands.registerCommand(command.internal, () => runEditorCommand(handler, client, command.external)),
        );
    }

    context.subscriptions.push(
        commands.registerCommand(Commands.GENERATE_EXPANDED_DOCUMENT.internal, (uri: Uri) =>
            requestExpandedDocument(uri, client),
        ),
    );

    context.subscriptions.push(
        commands.registerCommand(Commands.PREVIEW_EXPANDED_DOCUMENT.internal, previewExpandedDocument),
    );

    context.subscriptions.push(commands.registerCommand(Commands.PLANEMO_OPEN_SETTINGS.internal, openPlanemoSettings));

    context.subscriptions.push(
        commands.registerCommand(Commands.OPEN_TERMINAL_AT_DIRECTORY_ITEM.internal, (item: DirectoryTreeItem) =>
            openTerminalAtDirectoryItem(item),
        ),
    );

    notifyExtensionActive();
}

/** Runs a language server command and applies its result to the active editor. */
type EditorCommandHandler = (client: LanguageClient, command: string) => Promise<void>;

async function runEditorCommand(handler: EditorCommandHandler, client: LanguageClient, command: string) {
    try {
        await handler(client, command);
    } catch (err) {
        logger.error(`Command ${command} failed`, err);
        window.showErrorMessage(getErrorMessage(err));
    }
}

function setupAutoCloseTags(client: LanguageClient, context: ExtensionContext) {
    const tagProvider = (document: TextDocument, position: Position) =>
        commands.executeCommand<AutoCloseTagResult>(
            Commands.AUTO_CLOSE_TAGS.external,
            client.code2ProtocolConverter.asTextDocumentPositionParams(document, position),
        );
    context.subscriptions.push(activateTagClosing(tagProvider));
}

async function requestSortSingleParamAttrs(client: LanguageClient, command: string) {
    const activeEditor = window.activeTextEditor;
    if (!activeEditor) return;

    const isSaved = await ensureDocumentIsSaved(activeEditor);
    if (!isSaved) return;

    const document = activeEditor.document;

    const position = activeEditor.selection.active;
    const param = client.code2ProtocolConverter.asTextDocumentPositionParams(document, position);
    const response = await commands.executeCommand<ReplaceTextRangeResult>(command, param);
    if (!response) return;

    await activeEditor.edit((builder) => {
        builder.replace(cloneRange(response.replace_range), response.text);
    });
}

async function requestSortDocumentParamsAttrs(client: LanguageClient, command: string) {
    const activeEditor = window.activeTextEditor;
    if (!activeEditor) return;

    const isSaved = await ensureDocumentIsSaved(activeEditor);
    if (!isSaved) return;

    const document = activeEditor.document;

    const param = client.code2ProtocolConverter.asTextDocumentIdentifier(document);
    const response = await commands.executeCommand<Array<ReplaceTextRangeResult>>(command, param);
    if (!response) return;

    await applyReplacements(activeEditor, response);
    logger.info(`Applied ${response.length} text replacements`);
}

async function requestInsertSnippet(client: LanguageClient, command: string) {
    const activeEditor = window.activeTextEditor;
    if (!activeEditor) {
        logger.warn("No active editor available for snippet insertion");
        return;
    }

    const isSaved = await ensureDocumentIsSaved(activeEditor);
    if (!isSaved) {
        logger.warn("Document must be saved before inserting snippets");
        return;
    }

    const document = activeEditor.document;
    logger.debug(`Requesting snippet for command: ${command}`);

    const param = client.code2ProtocolConverter.asTextDocumentIdentifier(document);
    const response = await commands.executeCommand<GeneratedSnippetResult>(command, param);
    if (response?.error_message) {
        logger.error(`Snippet generation failed: ${response.error_message}`);
        window.showErrorMessage(response.error_message);
        return;
    }
    if (!response?.snippet) {
        logger.warn("Snippet generation returned empty result");
        return;
    }

    const snippet = new SnippetString(response.snippet);
    const location = response.replace_range
        ? cloneRange(response.replace_range)
        : new Position(response.position.line, response.position.character);
    await activeEditor.insertSnippet(snippet, location);
    logger.info(`Successfully inserted snippet for ${command}`);
}

async function requestWorkspaceEdits(client: LanguageClient, command: string) {
    const activeEditor = window.activeTextEditor;
    if (!activeEditor) {
        logger.warn("No active editor available for workspace edits");
        return;
    }
    const isSaved = await ensureDocumentIsSaved(activeEditor);
    if (!isSaved) {
        logger.warn("Document must be saved before applying workspace edits");
        return;
    }
    const document = activeEditor.document;
    const param = client.code2ProtocolConverter.asTextDocumentIdentifier(document);
    const response = await commands.executeCommand<WorkspaceEditResult>(command, param);
    if (response?.error_message) {
        window.showErrorMessage(response.error_message);
        return;
    }
    if (!response) return;

    await applyReplacements(activeEditor, response.edits);
    // Format the document after the edits
    await commands.executeCommand("editor.action.formatDocument");
}

async function applyReplacements(editor: TextEditor, replacements: ReplaceTextRangeResult[]) {
    await editor.edit((builder) => {
        for (const replacement of replacements) {
            builder.replace(cloneRange(replacement.replace_range), replacement.text);
        }
    });
}

async function pickParamReferenceToInsert(
    client: LanguageClient,
    command: string,
    pickerTitle: string = "Select a parameter reference to insert",
) {
    const activeEditor = window.activeTextEditor;
    if (!activeEditor) return;

    const document = activeEditor.document;

    const param = client.code2ProtocolConverter.asTextDocumentIdentifier(document);
    const response = await commands.executeCommand<ParamReferencesResult>(command, param);
    if (!response?.references?.length) return;

    const selected = await window.showQuickPick(response.references, { title: pickerTitle });
    if (!selected) return;

    await activeEditor.edit((editBuilder) => {
        editBuilder.insert(activeEditor.selection.active, selected);
    });
}

async function ensureDocumentIsSaved(editor: TextEditor): Promise<boolean> {
    if (editor.document.isDirty) {
        await editor.document.save();
    }
    return !editor.document.isDirty;
}

function openPlanemoSettings() {
    commands.executeCommand("workbench.action.openSettings", "galaxyTools.planemo");
}

function openTerminalAtDirectoryItem(item: DirectoryTreeItem) {
    const terminal = window.createTerminal({
        cwd: item.directoryUri.fsPath,
    });
    terminal.show(false);
}

function notifyExtensionActive() {
    commands.executeCommand("setContext", "galaxytools:isActive", true);
}

async function requestExpandedDocument(
    uri: Uri,
    client: LanguageClient,
): Promise<GeneratedExpandedDocument | undefined> {
    const document = await workspace.openTextDocument(uri);
    const param = client.code2ProtocolConverter.asTextDocumentIdentifier(document);
    const response = await commands.executeCommand<GeneratedExpandedDocument>(
        Commands.GENERATE_EXPANDED_DOCUMENT.external,
        param,
    );
    if (response?.error_message) {
        window.showErrorMessage(response.error_message);
        return undefined;
    }
    return response;
}

function convertToExpandedDocumentUri(fileUri: Uri) {
    const uri = changeUriScheme(fileUri, Constants.EXPAND_DOCUMENT_SCHEMA);
    return Uri.parse(`${uri.toString()}${Constants.EXPAND_DOCUMENT_URI_SUFFIX}`);
}

async function previewExpandedDocument() {
    const activeEditor = window.activeTextEditor;
    if (!activeEditor) return;
    const isSaved = await ensureDocumentIsSaved(activeEditor);
    if (!isSaved) return;

    const document = activeEditor.document;
    if (document.uri.scheme === Constants.EXPAND_DOCUMENT_SCHEMA || document.languageId !== Constants.LANGUAGE_ID) {
        return;
    }
    const expandedDocumentUri = convertToExpandedDocumentUri(document.uri);
    GalaxyToolsExpandedDocumentContentProvider.getInstance().update(expandedDocumentUri);
    const doc = await workspace.openTextDocument(expandedDocumentUri);
    await window.showTextDocument(doc, { preview: false, viewColumn: ViewColumn.Beside });
}
