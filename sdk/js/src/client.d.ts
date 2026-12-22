export declare const DEFAULT_PORT: 8765;

export interface Status {
  /** 1 a warning, 2 an error. */
  level: number;
  message: string;
}

export interface ConnectOptions {
  /** The bridge's port when `host` carries none (8765). */
  port?: number;
  /** Seconds to wait for the bridge (5). */
  timeout?: number;
  /** The bridge's and the library's warnings (default: printed). */
  onStatus?: (status: Status) => void;
}

export interface ListenOptions {
  /** End the listening this long after it began, messages or not. */
  seconds?: number;
  /** Reject with Timeout when no message comes for this long; the topic, when not there yet, is waited for this long. */
  timeout?: number;
  /** At most this many unread messages wait; past that the oldest are dropped (100). */
  queueSize?: number;
}

/** Connect by address or, in Node, by registered name. Node defaults to ROBOT then the selected robot. */
export declare function connect(host?: string, options?: ConnectOptions): Promise<Robot>;
/** The connection last made, still open; NotConnected otherwise. */
export declare function theRobot(): Robot;
/** Why `name` can't be a bus topic a program publishes, or null when it can. */
export declare function topicProblem(name: unknown): string | null;

export interface MotionOptions {
  source?: string; priority?: string; wait?: boolean; timeout?: number;
}
export interface Programs {
  deploy(path: string, options?: {name?: string; entry?: string; always?: boolean; timeout?: number}): Promise<Record<string, unknown>>;
  ls(): Promise<Record<string, unknown>[]>;
  logs(name: string, options?: {follow?: boolean; timeout?: number}): AsyncIterable<Record<string, unknown>>;
  start(name: string): Promise<Record<string, unknown>>;
  stop(name: string): Promise<Record<string, unknown>>;
  rm(name: string): Promise<Record<string, unknown>>;
}
export interface Skills {
  check(path: string): Promise<{ok: boolean; error?: string}>;
  deploy(path: string): Promise<Record<string, unknown>>;
  ls(): Promise<Record<string, unknown>[]>;
  rm(name: string): Promise<string>;
}
export declare class Robot {
  readonly program: Programs;
  readonly skill: Skills;
  say(text: string, options?: {timeout?: number}): Promise<{outcome: string}>;
  gesture(name: string, options?: MotionOptions): Promise<Record<string, unknown>>;
  move(frames: number[][], options?: MotionOptions & {name?: string; stepMs?: number}): Promise<Record<string, unknown>>;
  readonly url: string;
  readonly serverInfo: Record<string, unknown> | null;
  readonly closed: boolean;
  topics(): Array<{ topic: string; kind: "latest" | "event" | "unknown" }>;
  services(): string[];
  latest<T = unknown>(topic: string, options?: { timeout?: number }): Promise<T | null>;
  listen<T = unknown>(topic: string, options?: ListenOptions): Listener<T>;
  subscribe<T = unknown>(topic: string, fn: (message: T) => unknown, options?: { queueSize?: number }): Subscription;
  publish<T = unknown>(topic: string, msg: T, options?: { latest?: boolean }): void;
  call<Res = unknown>(service: string, request?: Record<string, unknown>, options?: { timeout?: number | null }): Promise<Res>;
  light(colour: Colour, level: number, seconds?: number | null, options?: { source?: string | null }): Promise<Glow>;
  close(): void;
  [Symbol.dispose](): void;
  [Symbol.asyncDispose](): Promise<void>;
}

export type Colour = "yellow" | "red" | "green" | "blue" | "cyan" | "purple" | "orange" | "pink" | "white" | "warm";

/** One light asked for with `robot.light()`: `release()` gives the ring back. */
export declare class Glow {
  /** Always null here: the JS kit does not wait for the ring's word. */
  readonly shown: boolean | null;
  release(): Promise<void>;
  [Symbol.asyncDispose](): Promise<void>;
}

export declare class Listener<T = unknown> implements AsyncIterableIterator<T> {
  readonly topic: string;
  /** How many messages were dropped for want of room. */
  readonly dropped: number;
  next(): Promise<IteratorResult<T, undefined>>;
  return(): Promise<IteratorResult<T, undefined>>;
  [Symbol.asyncIterator](): Listener<T>;
  close(): void;
  [Symbol.dispose](): void;
  [Symbol.asyncDispose](): Promise<void>;
}

export declare class Subscription {
  readonly dropped: number;
  /** Settles once the subscription has ended. */
  readonly done: Promise<void>;
  close(): void;
  [Symbol.dispose](): void;
  [Symbol.asyncDispose](): Promise<void>;
}
