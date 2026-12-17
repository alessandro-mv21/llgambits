import type { JsonSchema } from "../forms/schema";
import schemas from "./schemas.json";

/** The JSON Schema of each kind of content, by kind (`skills`, `units`...). */
export const kindSchemas = schemas.kinds as unknown as Record<
  string,
  JsonSchema
>;

/** The fields of a trigger that can match each event, by event. */
export const eventFilters = schemas.event_filters as Record<string, string[]>;
