import { IPlanemoConfiguration } from "../planemo/configuration";

export const Settings = {
    Server: {
        SILENT_INSTALL: "galaxyTools.server.silentInstall",
    },
    Completion: {
        MODE: "galaxyTools.completion.mode",
        AUTO_CLOSE_TAGS: "galaxyTools.completion.autoCloseTags",
    },

    Planemo: {
        ENABLED: "galaxyTools.planemo.enabled",
        ENV_PATH: "galaxyTools.planemo.envPath",
        GALAXY_ROOT: "galaxyTools.planemo.galaxyRoot",

        Testing: {
            ENABLED: "galaxyTools.planemo.testing.enabled",
            AUTO_DISCOVERY_ON_SAVE_ENABLED: "galaxyTools.planemo.testing.autoTestDiscoverOnSaveEnabled",
            EXTRA_PARAMS: "galaxyTools.planemo.testing.extraParams",
        },
    },
} as const;

export interface IServerConfiguration {
    silentInstall(): boolean;
    setSilentInstall(value: boolean): void;
}

export interface IWorkspaceConfiguration {
    server(): IServerConfiguration;
    planemo(): IPlanemoConfiguration;
}

export class ConfigValidationResult {
    private readonly errorMessages: string[] = [];

    constructor(
        private validPlanemo: boolean,
        private validGalaxyRoot: boolean,
    ) {}

    public isValidPlanemo(): boolean {
        return this.validPlanemo;
    }

    public isValidGalaxyRoot(): boolean {
        return this.validGalaxyRoot;
    }

    public isValid(): boolean {
        return this.errorMessages.length === 0;
    }

    public hasErrors(): boolean {
        return this.errorMessages.length > 0;
    }

    public addErrorMessage(errorMessage: string) {
        this.errorMessages.push(errorMessage);
    }

    public getErrorsAsString(): string {
        return this.errorMessages.join("\n");
    }
}
