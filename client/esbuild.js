// @ts-check
// Bundles the extension into dist/extension.js.
// Based on https://code.visualstudio.com/api/working-with-extensions/bundling-extension
// esbuild doesn't type-check: run `npm run check-types` (or `npm run watch:tsc`) for that.
const esbuild = require("esbuild");

const production = process.argv.includes("--production");
const watch = process.argv.includes("--watch");

/**
 * Prints build start/end and errors in the format of the `$esbuild-watch` problem matcher,
 * so the VS Code watch task knows when a build is done.
 * @type {import('esbuild').Plugin}
 */
const esbuildProblemMatcherPlugin = {
    name: "esbuild-problem-matcher",
    setup(build) {
        build.onStart(() => {
            console.log("[watch] build started");
        });
        build.onEnd((result) => {
            result.errors.forEach(({ text, location }) => {
                console.error(`✘ [ERROR] ${text}`);
                if (location) {
                    console.error(`    ${location.file}:${location.line}:${location.column}:`);
                }
            });
            console.log("[watch] build finished");
        });
    },
};

async function main() {
    const ctx = await esbuild.context({
        entryPoints: ["src/extension.ts"],
        bundle: true,
        format: "cjs",
        platform: "node",
        // Same as tsconfig.json, which webpack + ts-loader used before.
        target: "es2022",
        outfile: "dist/extension.js",
        // Provided by VS Code at runtime.
        external: ["vscode"],
        minify: production,
        sourcemap: !production,
        sourcesContent: false,
        // Keep non-ASCII text (e.g. iconv-lite code tables) as UTF-8 instead of \uXXXX escapes, which are much bigger.
        charset: "utf8",
        logLevel: "silent",
        plugins: [esbuildProblemMatcherPlugin],
    });
    if (watch) {
        await ctx.watch();
    } else {
        await ctx.rebuild();
        await ctx.dispose();
    }
}

main().catch((e) => {
    console.error(e);
    process.exit(1);
});
