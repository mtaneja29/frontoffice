import { simulateInBrowser } from "./browser";
import type { Simulate } from "./common";
import { SERVER_URL, simulateOnServer } from "./server";

export { SimulatorError, type Stage } from "./common";
export { wakeServer } from "./server";

/** False only when the site was built with the address of a server, which then does the work. */
export const runsInBrowser = !SERVER_URL;

export const simulateTrade: Simulate = runsInBrowser ? simulateInBrowser : simulateOnServer;
