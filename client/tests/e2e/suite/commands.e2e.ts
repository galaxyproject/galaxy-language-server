import * as assert from "assert";
import * as vscode from "vscode";
import {
    createSuiteSetup,
    openTempCopyOfFixtureInEditor,
    openTempDocumentInEditor,
    teardownTest,
    waitForDocumentText,
} from "./helpers";
import { Commands } from "../../../src/commands";

const UNSORTED_PARAMS_TOOL = [
    '<tool id="sort_params" name="Sort params" version="0.1.0">',
    "    <inputs>",
    '        <param label="First" type="integer" value="1" name="first"/>',
    '        <param optional="true" format="txt" name="second" type="data"/>',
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
    return xml.slice(start, end);
}

suite("Command Tests", () => {
    suiteSetup(createSuiteSetup("Commands"));
    teardown(teardownTest);

    test("Sort document params attributes sorts every param", async () => {
        const { document } = await openTempDocumentInEditor(UNSORTED_PARAMS_TOOL);

        await vscode.commands.executeCommand(Commands.SORT_DOCUMENT_PARAMS_ATTRS.internal);

        const expected = UNSORTED_PARAMS_TOOL.replace(
            '<param label="First" type="integer" value="1" name="first"/>',
            '<param name="first" type="integer" value="1" label="First"/>',
        ).replace(
            '<param optional="true" format="txt" name="second" type="data"/>',
            '<param name="second" type="data" format="txt" optional="true"/>',
        );
        await waitForDocumentText(document, (text) => text === expected);
    });

    test("Sort single param attributes sorts only the param at the cursor", async () => {
        const { document, editor } = await openTempDocumentInEditor(UNSORTED_PARAMS_TOOL);
        const cursor = document.positionAt(UNSORTED_PARAMS_TOOL.indexOf('name="second"'));
        editor.selection = new vscode.Selection(cursor, cursor);

        await vscode.commands.executeCommand(Commands.SORT_SINGLE_PARAM_ATTRS.internal);

        const expected = UNSORTED_PARAMS_TOOL.replace(
            '<param optional="true" format="txt" name="second" type="data"/>',
            '<param name="second" type="data" format="txt" optional="true"/>',
        );
        await waitForDocumentText(document, (text) => text === expected);
    });

    test("Generate tests inserts a test case for each conditional branch", async () => {
        const { document } = await openTempCopyOfFixtureInEditor("simple_conditional_01.xml");

        await vscode.commands.executeCommand(Commands.GENERATE_TESTS.internal);

        const text = await waitForDocumentText(document, (text) => text.includes("<test expect_num_outputs="));
        const tests = compact(getTestsSection(text));
        assert.ok(tests.includes('<param name="c1_action" value="a1"/>'), tests);
        assert.ok(tests.includes('<param name="c1_action" value="a2"/>'), tests);
    });

    test("Generate command inserts a command section for the inputs", async () => {
        const { document } = await openTempCopyOfFixtureInEditor("simple_conditional_01.xml");

        await vscode.commands.executeCommand(Commands.GENERATE_COMMAND.internal);

        const text = await waitForDocumentText(document, (text) => text.includes("<command>"));
        assert.ok(text.includes('#if str( $c1.c1_action ) == "a1":'), text);
        assert.ok(text.includes("TODO_argument '$c1.c1_a1_p1'"), text);
        assert.ok(text.includes('#elif str( $c1.c1_action ) == "a2":'), text);
    });

    test("Update tests nests test params in their conditional, repeat and section", async () => {
        const { document } = await openTempCopyOfFixtureInEditor("update_profile_simple_01.xml");

        await vscode.commands.executeCommand(Commands.UPDATE_TESTS.internal);

        const text = await waitForDocumentText(document, (text) =>
            getTestsSection(text).includes('<repeat name="rep1">'),
        );
        const tests = compact(getTestsSection(text));
        assert.ok(
            tests.includes(
                '<conditional name="c1"><param name="c1_action" value="a1"/><param name="c1_a1_p1" value="A 1"/></conditional>',
            ),
            tests,
        );
        assert.ok(tests.includes('<repeat name="rep1"><param name="rep1_p1" value="r"/></repeat>'), tests);
        assert.ok(tests.includes('<section name="int"><param name="int_test" value="1"/></section>'), tests);
        assert.ok(
            tests.includes(
                '<conditional name="c1"><param name="c1_action" value="a2"/><param name="c1_a2_p1" value="A 2"/></conditional>',
            ),
            tests,
        );
    });
});
