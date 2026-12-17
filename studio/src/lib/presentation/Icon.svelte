<script lang="ts">
  import icons from "./icons.json";

  interface Props {
    /** The name of an icon of the set (`icons.json`). One that is not in the set draws nothing. */
    name: string;
    /** Width and height in pixels. */
    size: number;
    /** The accessible name. Without one the icon is decoration and hidden from assistive technology. */
    label?: string;
  }

  let { name, size, label }: Props = $props();

  const set: Record<string, { path: string }> = icons;
  const icon = $derived(set[name]);
</script>

{#if icon}
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 512 512"
    width={size}
    height={size}
    role={label ? "img" : undefined}
    aria-label={label}
    aria-hidden={label ? undefined : "true"}
  >
    <path d={icon.path} fill="currentColor" />
  </svg>
{/if}
