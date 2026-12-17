<script lang="ts">
  import type { Snippet } from "svelte";
  import Control from "./Control.svelte";
  import { useForm } from "./context";
  import Field from "./Field.svelte";
  import { formatPath, type Path } from "./paths";
  import { describe, isScalar, type JsonSchema } from "./schema";

  interface Props {
    node: JsonSchema;
    value: unknown;
    onchange: (value: unknown) => void;
    path: Path;
    label: string;
    /** Buttons for this field, such as those of an item of a list. */
    actions?: Snippet;
  }

  let { node, value, onchange, path, label, actions }: Props = $props();

  const form = useForm();
  const uid = $props.id();
  const id = `field-${uid}`;

  const shape = $derived(describe(node));
  const inner = $derived(
    shape.kind === "nullable" ? describe(shape.inner) : shape,
  );
  // A single input or select has the label; anything else is a group.
  const labelled = $derived(isScalar(inner));
  const problems = $derived(form.errors(path));
  // The description of an item of a list is that of every item; the list says it.
  const help = $derived(
    typeof path[path.length - 1] === "number" ? undefined : node.description,
  );
  const describedby = $derived(
    [help ? `${id}-help` : "", problems.length > 0 ? `${id}-problems` : ""]
      .filter(Boolean)
      .join(" ") || undefined,
  );
</script>

<Field
  {id}
  {label}
  path={formatPath(path)}
  {labelled}
  {help}
  {problems}
  onclear={shape.kind === "nullable" && value !== null && value !== undefined
    ? () => onchange(null)
    : undefined}
  {actions}
>
  <Control
    {node}
    {value}
    {onchange}
    {path}
    {label}
    {id}
    {describedby}
    invalid={problems.length > 0}
  />
</Field>
