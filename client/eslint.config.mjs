// @ts-check
import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

export default defineConfig(
    {
        ignores: ["dist/", "out/", "node_modules/", ".vscode-test/", "glsenv/"],
    },
    {
        files: ["src/**/*.ts", "tests/**/*.ts"],
        languageOptions: {
            parser: tseslint.parser,
        },
        rules: {
            semi: ["error", "always"],
            quotes: ["error", "double", { avoidEscape: true, allowTemplateLiterals: true }],
        },
    },
);
