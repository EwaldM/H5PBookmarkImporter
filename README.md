# H5P Bookmark Importer

Python 3.10+ command-line utility for standalone H5P Interactive Video packages. No third-party Python packages required. Recursive processing of embedded Interactive Video instances is reserved for a future release; the standalone text format will remain compatible.

## Quick start

Place a compatible standalone Interactive Video template named `template.h5p` beside `h5p_bookmark_importer.py`. The template may contain a placeholder video, which is replaced when creating a package.

Create a new package from a local MP4 or WebM:

```powershell
py -3 h5p_bookmark_importer.py "C:\Videos\Training.mp4"
```

`Training.bookmarks.txt` is required in both cases. If `Training.h5p` already exists, this replaces its video and entire bookmark list together, preserving other content and settings. Otherwise the script creates `Training.h5p` with the video and bookmarks. Missing or invalid bookmarks cause an error without changing an existing package or publishing a partial one. An intentionally empty bookmark file is valid and produces an empty bookmark list.

Alternatively, pass `Training.bookmarks.txt` directly. If `Training.h5p` exists, all its bookmarks are replaced. Otherwise the script looks for a same-directory, same-base-name MP4 or WebM and creates the H5P package. If no video exists, or multiple matching videos exist, it reports an error.

Update an existing package in place (no backup):

```powershell
py -3 h5p_bookmark_importer.py Training.h5p
```

Use `--output Updated.h5p` to preserve the original. Every import requires a bookmark file and replaces the entire bookmark list. The bookmark text file is the authoritative source for the complete list.

Export bookmarks and all embedded video sources:

```powershell
py -3 h5p_bookmark_importer.py Training.h5p --export
```

Export writes the bookmark list and original video bytes beside the H5P package without modifying it. A single embedded video is named `Training.mp4` (or its original extension). Multiple embedded sources are numbered in H5P source order, across formats, with optional quality labels appended: `Training_1_1080p.mp4`, `Training_2_720p.webm`, `Training_3.mp4`. Whitespace and filename-incompatible characters in labels are replaced with underscores. External video URLs are skipped with a warning; a package with no embedded video is rejected. Missing referenced files cause an error. Empty bookmark lists produce empty text files. All destinations are checked before writing, and files are staged before publication. Use `--overwrite` to replace existing export files. Export does not accept `--output` or `--bookmarks`. Import still supports a single video; to reimport one of several exported alternatives, rename the chosen video to match the bookmark file base name.

Explicit first arguments `create`, `update` and `export` are also accepted. Without an explicit mode, the input extension and corresponding files determine the operation. Explicit create uses the template; explicit update accepts H5P input; explicit export accepts H5P input. Use `--bookmarks PATH` to select an alternative bookmark file with video or H5P input. Matching video filenames follow the operating system's case convention.

## Bookmark format

UTF-8 text, one timestamp and label per line, separated by whitespace. Blank lines are ignored.

```text
00:00 Introduction
95 Modelling fundamentals
05:12 Creating a class diagram
01:02:15 Summary
```

Integer seconds, MM:SS and HH:MM:SS are supported on import. Export always writes MM:SS, with at least two digits for minutes and exactly two for seconds; minutes can exceed 59 (for example, 62:15). Fractional timestamps are not accepted as input; existing fractional bookmarks are rounded to the nearest second with a warning on export. Labels are literal text. Imported bookmarks are sorted; exact duplicates are skipped and differing labels at the same timestamp produce a warning.

## Options

| Option | Meaning |
| --- | --- |
| `--bookmarks PATH` | Explicit bookmark input file |
| `--template PATH` | Alternative template in create mode |
| `--output PATH` | Alternative H5P output path (create/update only) |
| `--overwrite` | Permit replacement of an existing output |
| `--title TITLE` | Override the package title (and start-screen title in create mode) |
| `--show-bookmark-menu true/false` | Override bookmark menu on load |
| `--keep-local-config` | Preserve content/config.json |
| `--export` | Export bookmarks and all embedded videos beside the H5P file |
| `--help` | Show help |

The default output is the corresponding .h5p file in the input directory. In-place updates of existing corresponding H5P packages are automatic, regardless of whether the input is a video, bookmark file or H5P file. Alternative existing outputs, export destinations and explicit template-based creation over an existing output require --overwrite. The template itself cannot be overwritten by creation. Output is written to a temporary file and validated before publication. No automatic backup is created.

Creation replaces the video and removes template interactions, bookmarks, summary, submit screens, subtitle tracks and old content media. Behavioural settings and bundled libraries are retained. The title is derived from the video filename with underscores and full stops replaced by spaces. Bookmark-only updates preserve the existing video and unrelated content. Video replacement preserves existing interactions, submit screens, summary tasks, subtitles, poster images, settings and titles unless explicitly overridden, and warns about retained video-dependent content when present. Verify that retained content is compatible with the new video. Local config is preserved in all updates and removed only during template-based creation unless --keep-local-config is supplied.

Reference versions: H5P.InteractiveVideo 1.27 and H5P.Video 1.6. Other versions produce warnings; required JSON structures and dependencies must be present. The main library must be H5P.InteractiveVideo. The importer does not transcode or inspect video codecs or duration. Timestamp syntax is validated, but bookmark timestamps are not checked against video duration.

## Windows shortcut

Create a shortcut to Import-H5P.cmd and drop a video, .bookmarks.txt or H5P file onto it. The launcher keeps the console open. All three input types update a corresponding existing H5P package in place by default. A video input always requires the corresponding bookmark file, even when updating an existing package.

For export, create a separate shortcut to `Export-H5P.cmd` and drop a standalone Interactive Video H5P file onto it. The launcher extracts all embedded videos and the bookmark text file beside the package, keeps the console open and preserves the original H5P. Existing export files are protected by default. To allow replacement, add `--overwrite` after the launcher path in the shortcut target or run `Export-H5P.cmd Training.h5p --overwrite` from the command line.

Use the matching multi-resolution shortcut icons via **Properties → Shortcut → Change Icon**: [Import (yellow inward arrow)](assets/H5P-Bookmark-Importer.ico) and [Export (green outward arrow)](assets/H5P-Bookmark-Exporter.ico). Both icons are original artwork for this project and covered by the project licence.

## Tests

```powershell
py -3 -m unittest discover -s tests -v
```

Tests use synthetic archives to exercise package transformations, not video playback. Exit code 0 indicates success and 2 indicates validation or processing failure.

## Licence

MIT. Bundled H5P libraries and externally supplied video content retain their respective licences.

## References

- [H5P Interactive Video](https://github.com/h5p/h5p-interactive-video)
- [H5P Video](https://github.com/h5p/h5p-video)
