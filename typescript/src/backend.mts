/** Optional protocol and synchronized-file helpers for backend implementers. */
export {
  ExecutionPipe,
  executeProcess,
  stageFiles,
  collectFiles,
} from "./backends.mjs";
export { prepareGuest, type GuestExchange } from "./guest.mjs";
