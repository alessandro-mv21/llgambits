<script lang="ts">
  import { asApiError, type ApiError } from "../api/client";
  import Button from "../ui/Button.svelte";
  import ErrorNotice from "../workspace/ErrorNotice.svelte";
  import { imageName, uploadImage } from "./images";
  import { presentation } from "./presentation.svelte";

  interface Props {
    /** What the field is for, as its group's name: "Image". */
    label: string;
    /** The names of the project's images. */
    images: readonly string[];
    /** The image the look has; undefined for none. */
    value: string | undefined;
    /** The designer picked an image, or added one: its name. */
    onpick: (name: string) => void;
  }

  let { label, images, value, onpick }: Props = $props();

  let input: HTMLInputElement | undefined = $state();
  let busy = $state(false);
  let failure: ApiError | null = $state(null);
  /** The file the server refused because an image of its name exists. */
  let clash: File | null = $state(null);

  async function send(file: File, replace: boolean) {
    busy = true;
    failure = null;
    clash = null;
    try {
      onpick(await uploadImage(file, replace));
    } catch (error) {
      failure = asApiError(error);
      if (
        failure.status === 409 &&
        failure.message.startsWith("An image named")
      ) {
        clash = file;
      }
    } finally {
      busy = false;
    }
  }

  function add(event: Event & { currentTarget: HTMLInputElement }) {
    const file = event.currentTarget.files?.[0];
    event.currentTarget.value = "";
    if (file !== undefined) void send(file, false);
  }
</script>

<div class="picker" role="group" aria-label={label}>
  {#if images.length > 0}
    <ul>
      {#each images as name (name)}
        <li>
          <button
            type="button"
            aria-label={name}
            title={name}
            aria-pressed={name === value}
            onclick={() => onpick(name)}
          >
            <img src={presentation.assetUrl(name)} alt="" />
          </button>
        </li>
      {/each}
    </ul>
  {:else}
    <p class="none">The project has no images yet.</p>
  {/if}
  <div>
    <Button disabled={busy} onclick={() => input?.click()}>
      {busy ? "Adding…" : "Add image…"}
    </Button>
    <input
      bind:this={input}
      type="file"
      accept="image/png,image/jpeg,image/webp"
      hidden
      onchange={add}
    />
  </div>
  {#if failure}<ErrorNotice error={failure} />{/if}
  {#if clash}
    <div>
      <Button disabled={busy} onclick={() => clash && void send(clash, true)}>
        Replace {imageName(clash)}
      </Button>
    </div>
  {/if}
</div>

<style>
  .picker {
    display: flex;
    flex-direction: column;
    gap: var(--space-2);
  }
  ul {
    display: flex;
    flex-wrap: wrap;
    gap: var(--space-1);
    margin: 0;
    padding: 0;
    list-style: none;
  }
  button {
    display: block;
    width: 40px;
    height: 40px;
    padding: 0;
    overflow: hidden;
    cursor: pointer;
    background: var(--sunken);
    border: var(--rule-width) solid var(--border);
    border-radius: var(--radius-sm);
  }
  button[aria-pressed="true"] {
    border: 2px solid var(--ink);
  }
  img {
    width: 100%;
    height: 100%;
    object-fit: cover;
  }
  .none {
    margin: 0;
    font-size: var(--text-sm);
    color: var(--ink-muted);
  }
</style>
