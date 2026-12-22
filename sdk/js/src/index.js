// Connect to your robot with the JavaScript kit.
export { connect, theRobot, topicProblem, Robot, Glow, Listener, Subscription, DEFAULT_PORT } from "./client.js";
export { RobotError, NotConnected, ServiceError, Timeout, UnknownService, UnknownTopic } from "./errors.js";
export { CATALOG as catalog } from "./catalog.js";
export * as api from "./api.js";

import { theRobot } from "./client.js";
import { programs, skills } from "./operations.js";
export { robot } from "./operations.js";
export const program = programs(theRobot);
export const skill = skills(theRobot);
export const say = (...args) => theRobot().say(...args);
export const gesture = (...args) => theRobot().gesture(...args);
export const move = (...args) => theRobot().move(...args);
export const light = (...args) => theRobot().light(...args);
