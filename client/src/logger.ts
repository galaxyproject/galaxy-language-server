import { window, LogOutputChannel } from "vscode";

/**
 * Interface for logging operations
 */
export interface ILogger {
    /**
     * Log an informational message
     * @param message The message to log
     */
    info(message: string): void;
    /**
     * Log an error message
     * @param message The error message to log
     */
    error(message: string): void;
    /**
     * Log a warning message
     * @param message The warning message to log
     */
    warn(message: string): void;
    /**
     * Log a debug message
     * @param message The debug message to log
     */
    debug(message: string): void;
    /**
     * Show the output channel in the VS Code UI
     */
    show(): void;
    /**
     * Append a raw message without any prefix
     * Useful for messages that should not be prefixed
     * @param message The message to append
     */
    appendLine(message: string): void;
    /**
     * Get the underlying LogOutputChannel.
     * 
     * **NOTE:** Avoid using this method for regular logging; use the other methods instead.
     * 
     * Useful for passing to other APIs that require a LogOutputChannel.
     * @returns The LogOutputChannel instance
     */
    getOutputChannel(): LogOutputChannel;
}

/**
 * Logger implementation using a VS Code LogOutputChannel, which adds the timestamp and the log level
 * to each message and hides messages below the log level the user chose.
 */
class Logger implements ILogger {
    private outputChannel: LogOutputChannel;

    constructor(channelName: string) {
        this.outputChannel = window.createOutputChannel(channelName, { log: true });
    }

    info(message: string): void {
        this.outputChannel.info(message);
    }

    error(message: string): void {
        this.outputChannel.error(message);
    }

    warn(message: string): void {
        this.outputChannel.warn(message);
    }

    debug(message: string): void {
        this.outputChannel.debug(message);
    }

    show(): void {
        this.outputChannel.show();
    }

    appendLine(message: string): void {
        this.outputChannel.appendLine(message);
    }

    /**
     * Get the underlying LogOutputChannel for compatibility
     */
    getOutputChannel(): LogOutputChannel {
        return this.outputChannel;
    }
}

// Create and export the logger instance
export const logger: ILogger = new Logger("Galaxy Tools Language Server");
