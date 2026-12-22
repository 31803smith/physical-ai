export { connect, theRobot, topicProblem, Robot, Glow, Colour, Listener, Subscription, DEFAULT_PORT } from "./client.js";
export type { ConnectOptions, ListenOptions, Status } from "./client.js";
export { RobotError, NotConnected, ServiceError, Timeout, UnknownService, UnknownTopic } from "./errors.js";
export { CATALOG as catalog } from "./catalog.js";
export * as api from "./api.js";

import type { Robot as Connection } from "./client.js";
export type { MotionOptions, Programs, Skills } from "./client.js";
export interface NamedRobot {
  name: string; model: string; address: string; virtual: boolean; current: boolean;
}
export declare const robot: {
  ls(): Promise<NamedRobot[]>;
  new(model: string, name?: string): Promise<NamedRobot>;
  use(name: string): Promise<NamedRobot>;
  info(name?: string): Promise<NamedRobot>;
};
export declare const program: Connection["program"];
export declare const skill: Connection["skill"];
export declare const say: Connection["say"];
export declare const gesture: Connection["gesture"];
export declare const move: Connection["move"];
export declare const light: Connection["light"];
