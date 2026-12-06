import * as assert from "assert";
import * as vscode from "vscode";
import { createSuiteSetup, openTempCopyOfFixtureInEditor, openTempDocumentInEditor, teardownTest } from "./helpers";
import { Commands } from "../../../src/commands";

const FIRST_PARAM = '<param label="First" type="integer" value="1" name="first"/>';
const FIRST_PARAM_SORTED = '<param name="first" type="integer" value="1" label="First"/>';
const SECOND_PARAM = '<param optional="true" format="txt" name="second" type="data"/>';
const SECOND_PARAM_SORTED = '<param name="second" type="data" format="txt" optional="true"/>';

const UNSORTED_PARAMS_TOOL = [
    '<tool id="sort_params" name="Sort params" version="0.1.0">',
    "    <inputs>",
    `        ${FIRST_PARAM}`,
    `        ${SECOND_PARAM}`,
    "    </inputs>",
    "</tool>",
    "",
].join("\n");

/** Collapses the whitespace between tags, so assertions don't depend on formatting. */
function compact(xml: string): string {
    return xml.replace(/>\s+</g, "><").trim();
}

function getTestsSection(xml: string): string {
    const start = xml.indexOf("<tests>");
    const end = xml.indexOf("</tests>");
    assert.ok(start >= 0 && end > start, `Expected a <tests> section in:\n${xml}`);
    return compact(xml.slice(start, end));
}

function assertIncludes(text: string, ...fragments: string[]): void {
    for (const fragment of fragments) {
        assert.ok(text.includes(fragment), `Expected "${fragment}" in:\n${text}`);
    }
}

suite("Command Tests", () => {
    suiteSetup(createSuiteSetup("Commands"));
    teardown(teardownTest);

    test("Sort document params attributes sorts every param", async () => {
        const { document } = await openTempDocumentInEditor(UNSORTED_PARAMS_TOOL);

        await vscode.commands.executeCommand(Commands.SORT_DOCUMENT_PARAMS_ATTRS.internal);

        const expected = UNSORTED_PARAMS_TOOL.replace(FIRST_PARAM, FIRST_PARAM_SORTED).replace(
            SECOND_PARAM,
            SECOND_PARAM_SORTED,
        );
        assert.strictEqual(document.getText(), expected);
    });

    test("Sort single param attributes sorts only the param at the cursor", async () => {
        const { document, editor } = await openTempDocumentInEditor(UNSORTED_PARAMS_TOOL);
        const cursor = document.positionAt(UNSORTED_PARAMS_TOOL.indexOf(SECOND_PARAM) + 1);
        editor.selection = new vscode.Selection(cursor, cursor);

        await vscode.commands.executeCommand(Commands.SORT_SINGLE_PARAM_ATTRS.internal);

        assert.strictEqual(document.getText(), UNSORTED_PARAMS_TOOL.replace(SECOND_PARAM, SECOND_PARAM_SORTED));
    });

    test("Generate tests inserts a test case for each conditional branch", async () => {
        const { document } = await openTempCopyOfFixtureInEditor("simple_conditional_01.xml");

        await vscode.commands.executeCommand(Commands.GENERATE_TESTS.internal);

        assertIncludes(
            getTestsSection(document.getText()),
            '<param name="c1_action" value="a1"/>',
            '<param name="c1_action" value="a2"/>',
        );
    });

    test("Generate command inserts a command section for the inputs", async () => {
        const { document } = await openTempCopyOfFixtureInEditor("simple_conditional_01.xml");

        await vscode.commands.executeCommand(Commands.GENERATE_COMMAND.internal);

        assertIncludes(
            document.getText(),
            "<command>",
            '#if str( $c1.c1_action ) == "a1":',
            "TODO_argument '$c1.c1_a1_p1'",
            '#elif str( $c1.c1_action ) == "a2":',
        );
    });

    test("Update tests nests test params in their conditional, repeat and section", async () => {
        const { document } = await openTempCopyOfFixtureInEditor("update_profile_simple_01.xml");

        await vscode.commands.executeCommand(Commands.UPDATE_TESTS.internal);

        assertIncludes(
            getTestsSection(document.getText()),
            '<conditional name="c1"><param name="c1_action" value="a1"/><param name="c1_a1_p1" value="A 1"/></conditional>',
            '<repeat name="rep1"><param name="rep1_p1" value="r"/></repeat>',
            '<section name="int"><param name="int_test" value="1"/></section>',
            '<conditional name="c1"><param name="c1_action" value="a2"/><param name="c1_a2_p1" value="A 2"/></conditional>',
        );
    });
});
