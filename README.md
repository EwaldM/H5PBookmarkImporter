# H5P Bookmark Importer

Python 3.10+ command-line utility for standalone H5P Interactive Video packages. No third-party Python packages required. Recursive processing of embedded Interactive Video instances is reserved for a future release; the standalone text format will remain compatible.

## Quick start

Place a compatible standalone Interactive Video template named `template.h5p` beside `h5p_bookmark_importer.py`. The template may contain a placeholder video, which is replaced when creating a package.

Create a new package from a local MP4 or WebM:

```powershell
py -3 h5p_bookmark_importer.py "C:\Videos\Training.mp4"
```

If `Training.h5p` already exists, this replaces only its video, preserving bookmarks, interactions, settings and other content. Otherwise `Training.bookmarks.txt` is required; the script creates `Training.h5p` with the video and bookmarks. Missing bookmarks cause an error without publishing a partial package.

Alternatively, pass `Training.bookmarks.txt` directly. If `Training.h5p` exists, all its bookmarks are replaced. Otherwise the script looks for a same-directory, same-base-name MP4 or WebM and creates the H5P package. If no video exists, or multiple matching videos exist, it reports an error.

Update an existing package in place (no backup):

```powershell
py -3 h5p_bookmark_importer.py Training.h5p --overwrite
```

Use `--output Updated.h5p` to preserve the original. Update requires a bookmark file and appends by default; add `--replace` to replace the entire list.

Export bookmarks:

```powershell
py -3 h5p_bookmark_importer.py Training.h5p --export
```

Explicit first arguments `create`, `update` and `export` are also accepted. Without an explicit mode, the input extension and corresponding files determine the operation.

## Bookmark format

UTF-8 text, one timestamp and label per line, separated by whitespace. Blank lines are ignored.

```text
00:00 Introduction
95 Modelling fundamentals
05:12 Creating a class diagram
01:02:15 Summary
```

Integer seconds, MM:SS and HH:MM:SS are supported. Fractional timestamps are not accepted as input; existing fractional bookmarks are preserved in append mode and rounded to the nearest second with a warning on export. Labels are literal text. Imported bookmarks are sorted; exact duplicates are skipped and differing labels at the same timestamp produce a warning.

## Options

| Option | Meaning |
| --- | --- |
| `--bookmarks PATH` | Explicit bookmark input file |
| `--template PATH` | Alternative template in create mode |
| `--output PATH` | Alternative output path |
| `--overwrite` | Permit replacement of an existing output |
| `--replace` | Replace existing bookmarks in update mode |
| `--title TITLE` | Override the package title (and start-screen title in create mode) |
| `--show-bookmark-menu true/false` | Override bookmark menu on load |
| `--keep-local-config` | Preserve content/config.json |
| `--export` | Export to the default .bookmarks.txt file or --output |
| `--help` | Show help |

The default output for creation is the video filename with .h5p extension. In update mode it is the input H5P path, so explicit --overwrite is required for in-place updates. Automatic video and bookmark inputs authorise in-place replacement of their corresponding existing H5P package without --overwrite. Other existing outputs still require --overwrite. Output is written to a temporary file and validated before publication. No automatic backup is created.

Creation replaces the video and removes template interactions, bookmarks, summary, submit screens, subtitle tracks and old content media. Behavioural settings and bundled libraries are retained. The title is derived from the video filename with underscores and full stops replaced by spaces. Update preserves existing video, interactions, settings and title unless explicitly overridden. Local config is preserved in automatic in-place replacement; otherwise it is removed by default unless --keep-local-config is supplied.

Reference versions: H5P.InteractiveVideo 1.27 and H5P.Video 1.6. Other versions produce warnings; required JSON structures and dependencies must be present. The main library must be H5P.InteractiveVideo. The importer does not transcode or inspect video codecs or duration.

## Windows shortcut

Create a shortcut to Import-H5P.cmd and drop a video, .bookmarks.txt or H5P file onto it. The launcher keeps the console open. Direct H5P input requires an explicit --overwrite or --output argument to update; configure a shortcut with the desired option or run the command directly.

Use the supplied [multi-resolution shortcut icon](assets/H5P-Bookmark-Importer.ico) via the shortcut's **Properties → Shortcut → Change Icon**. The icon is original artwork for this project and covered by the project licence.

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
