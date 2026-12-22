export const Constants = {
    IS_WIN: process.platform === "win32",
    LS_VENV_NAME: "glsenv",
    GALAXY_LS_PACKAGE: "galaxy-language-server",
    GALAXY_LS: "galaxyls",
    GALAXY_LS_VERSION: "0.17.0",
    GALAXY_LS_CONSTRAINTS_FILE: "server-constraints.txt",
    LANGUAGE_ID: "galaxytool",
    TOOL_DOCUMENT_EXTENSION: "xml",

    PYTHON_UNIX: "python3",
    PYTHON_WIN: "python.exe",
    REQUIRED_PYTHON_VERSION: "3.11+",

    EXPAND_DOCUMENT_SCHEMA: "gls-expand",
    EXPAND_DOCUMENT_URI_SUFFIX: "%20%28Expanded%29",

    PLANEMO_TEST_OUTPUT_CHANNEL: "Planemo Tests",
    PLANEMO_INDIVIDUAL_TEST_MIN_VERSION: "0.75.43",
} as const;

export const DiagnosticCodes = {
    INVALID_EXPANDED_TOOL: 101,
} as const;
