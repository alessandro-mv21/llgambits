<script lang="ts">
  interface Props {
    id?: string;
    /** The value of the selected option; empty or undefined for none. */
    value: string | undefined;
    options: readonly { value: string; label: string }[];
    /** Text of the empty option, shown while nothing is selected. */
    placeholder: string;
    onchange: (value: string) => void;
    /** Accessible name when no label points to the select. */
    label?: string;
    describedby?: string;
    invalid?: boolean;
  }

  let {
    id,
    value,
    options,
    placeholder,
    onchange,
    label,
    describedby,
    invalid,
  }: Props = $props();

  // A value that is not among the options stays visible, marked as unknown.
  const unknown = $derived(
    value !== undefined &&
      value !== "" &&
      !options.some((o) => o.value === value),
  );
</script>

<select
  {id}
  aria-label={label}
  aria-describedby={describedby}
  aria-invalid={invalid ? true : undefined}
  value={value ?? ""}
  onchange={(event) => onchange(event.currentTarget.value)}
>
  {#if value === undefined || value === ""}
    <option value="" disabled>{placeholder}</option>
  {/if}
  {#if unknown}
    <option {value}>{value} (unknown)</option>
  {/if}
  {#each options as option (option.value)}
    <option value={option.value}>{option.label}</option>
  {/each}
</select>
