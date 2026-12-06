import * as path from "path";
// eslint-disable-next-line @typescript-eslint/no-require-imports -- the CommonJS form, as esModuleInterop is off
import Mocha = require("mocha");
import { glob } from "glob";

export async function run(): Promise<void> {
    // Create the mocha test
    const mocha = new Mocha({
        ui: "tdd",
        color: true,
        timeout: 240000,
        inlineDiffs: true,
    });

    const testsRoot = path.resolve(__dirname, "..");

    const files = await glob("**/**.e2e.js", { cwd: testsRoot });

    // Add files to the test suite
    files.forEach((f) => mocha.addFile(path.resolve(testsRoot, f)));

    return new Promise((c, e) => {
        try {
            // Run the mocha test
            mocha.run((failures) => {
                if (failures > 0) {
                    e(new Error(`${failures} tests failed.`));
                } else {
                    c();
                }
            });
        } catch (err) {
            e(err instanceof Error ? err : new Error(String(err)));
        }
    });
}
