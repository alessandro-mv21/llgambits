import { getContext, setContext } from "svelte";
import type { Choice } from "./choices";
import type { Path } from "./paths";

/** What a control asks of the form it is in. */
export interface FormContext {
  /** The engine's problems with the field at a path, in words. */
  errors(path: Path): readonly string[];
  /** What a reference of a kind can point to (`x-refers-to`). */
  choices(kind: string): readonly Choice[];
}

const KEY = Symbol("form");

/** Makes a form context available to the controls below. */
export function provideForm(form: FormContext): void {
  setContext(KEY, form);
}

/** Gives the context of the form a control is in. */
export function useForm(): FormContext {
  return getContext<FormContext>(KEY);
}
