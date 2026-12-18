import { api, ApiError, unwrap } from "../api/client";
import { project } from "../state/project.svelte";
import { presentation } from "./presentation.svelte";

const TYPES: Record<string, string> = {
  png: "image/png",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  webp: "image/webp",
};

/**
 * The name an image of the project gets from the name of the file the
 * designer chose: lowercase, every run of characters other than letters,
 * digits, `_` and `-` one `-`, at most 64 characters before the extension,
 * `image` when nothing is left. The extension is kept (`jpeg` too) when the
 * server takes it, and otherwise comes from the file's type; an extension
 * the server does not take is left for it to refuse; a file with none has
 * none (no trailing dot).
 *
 * Args:
 *   file: The file chosen.
 */
export function imageName(file: Pick<File, "name" | "type">): string {
  const dot = file.name.lastIndexOf(".");
  const stem = dot > 0 ? file.name.slice(0, dot) : file.name;
  const typed = dot > 0 ? file.name.slice(dot + 1).toLowerCase() : "";
  const extension =
    typed in TYPES
      ? typed
      : (Object.entries(TYPES).find(([, type]) => type === file.type)?.[0] ??
        typed);
  const name =
    stem
      .toLowerCase()
      .replace(/[^a-z0-9_-]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 64) || "image";
  return extension === "" ? name : `${name}.${extension}`;
}

/**
 * Adds an image to the project and hands the revision it made to the
 * project, so that the looks load the images again. An image that replaces
 * another makes every look that shows an image fetch its image again.
 *
 * Args:
 *   file: The file chosen.
 *   replace: Whether an image of the same name may be overwritten.
 *
 * Returns:
 *   The name the image has in the project.
 *
 * Throws:
 *   ApiError: If the server refuses (the name, the type, the bytes, the size,
 *     an image of that name that exists and `replace` is false) or cannot be
 *     reached.
 */
export async function uploadImage(
  file: File,
  replace = false,
): Promise<string> {
  const path = project.summary?.path;
  if (path === undefined) {
    throw new ApiError(0, { message: "No project is open." });
  }
  const name = imageName(file);
  const saved = await unwrap(
    api.PUT("/api/assets/{name}", {
      params: {
        path: { name },
        query: replace ? { project: path, replace } : { project: path },
      },
      // The body is the file itself, whatever the client thinks a body is.
      body: file as unknown as string,
      bodySerializer: (body) => body,
      headers: {
        "Content-Type": TYPES[name.split(".").pop() ?? ""] ?? file.type,
      },
    }),
  );
  if (replace) presentation.imageReplaced();
  void project.sync(saved.revision);
  return saved.name;
}
