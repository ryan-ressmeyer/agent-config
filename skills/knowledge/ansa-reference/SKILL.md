---
name: ansa-reference
description: Use when a task needs facts or usage guidance about ANSA, including remotes, CLI or HTTP access, graph concepts, papers, notes, collections, themes, citations, PDF handling, queries, or database maintenance.
---

# ANSA Reference

ANSA is a plugin-driven knowledge graph with a CLI and HTTP API over the same daemon. It is the backing store for Ryan's literature graph, but its graph, client, and operational conventions also apply outside literature-review workflows.

## Authority and discovery

The active daemon is authoritative for its loaded types, plugins, and commands:

- `GET /api/manifest` — loaded node types, edge types, and plugins.
- `GET /api/commands` — current machine-readable CLI command tree.
- `ansa --help` and nested `--help` — current installed CLI surface.
- `~/.config/ansa/remotes.yaml` — configured remotes and default selection.

The local source checkout is `~/repos/ansa-kg/`. Use these files when implementation detail is required:

- `README.md` — architecture, installation, and remote-client overview.
- `packages/ansa-api/src/ansa_api/command_specs.py` — core command specifications.
- `packages/ansa-api/src/ansa_api/routes.py` — core HTTP routes.
- `plugins/ansa-papers/src/ansa_papers/{command_specs.py,api.py}` — paper commands and routes.
- `plugins/ansa-notes/src/ansa_notes/{command_specs.py,api.py}` — note commands and routes.
- `plugins/ansa-collections/src/ansa_collections/{command_specs.py,api.py}` — collection commands and routes.

Prefer runtime discovery over copying complete command or endpoint tables into skills. The deployed daemon and local checkout may be on different revisions; check the daemon before relying on source-only behavior.

## Access and remotes

`ansa` is installed as a uv tool and is available to interactive and non-interactive processes. The usual remote is named `kamaji`; resolve its URL from `~/.config/ansa/remotes.yaml` rather than hard-coding it. Select another remote with `--remote NAME` or `ANSA_REMOTE=NAME`.

Local and remote commands use the same specs. Help can include local commands missing on an older daemon, so check `/api/commands` for server support. For a multi-step script, reuse one `with Client.over_http(url) as client:` from `ansa_cli.client` for the whole task. Resolve the URL from `ansa connect --list` using `ANSA_REMOTE` or the configured default. Run Python through `uv run` in the ANSA workspace.

A cheap orientation check is:

```bash
ansa node list --type paper --limit 1 --fields title,citekey
```

For type/plugin discovery without a large data response, inspect `/api/manifest`. If the remote is unavailable, ANSA-backed work cannot proceed; report the connection failure rather than inventing a filesystem fallback.

## Graph concepts

- A node has a UUID, type, indexed top-level fields, and additional properties.
- Edges connect source and target UUIDs and have an edge type.
- Plugins register node types, edge types, commands, routes, and storage roots.
- Full-text search and structured query are different operations.
- File-backed values such as paper PDFs, extracted text, note bodies, and attachments may be represented by `file_ref` metadata rather than inline bytes.

Structured `where` clauses operate on queryable top-level fields. Deep values under raw provider payloads such as `properties._raw.*` are not generally filterable; retrieve a bounded candidate set and filter those values client-side.

`ansa query run` requires `--inline` YAML or `--file`. Use `ansa node get <UUID>` for any node. Full-text search covers paper titles, abstracts and authors, note content, book metadata and collections. It neither resolves citekeys nor searches paper scratchpads.

## Papers and identifiers

A paper's durable graph identity is its UUID. A citekey is a human-readable property used in notes and downstream citations. DOI, PMID, arXiv ID, citekey, title fragments, and UUIDs are lookup inputs, not interchangeable identities.

For 1–500 known UUIDs, exact case-sensitive citekeys or DOIs, use one `paper get` call, mixing identifiers as needed. DOI comparison ignores ASCII case and resolver or `doi:` prefixes, but preserves punctuation and percent escapes. Quote identifiers in the shell.

```bash
ansa paper get vaswani2017attention '10.1234/example' --fields citekey,doi,title,year --brief
```

The equivalent HTTP request is `POST /api/papers/get?fields=citekey,doi,title,year` with `{"identifiers":["key1","key2"]}`. In Python use `client.get_papers(keys, fields="citekey,doi,title,year")`. One input returns a node or an error (404 missing, 409 ambiguous). A batch returns one row per input, in order, including repeats. Inspect every row even on success: `status` and `error` identify a failed match; a 409 includes `candidates` (UUIDs). Fetch candidates by UUID with `node get` or a paper query on `id` and ask the user to distinguish them. Never pick the first match.

On older daemons without `paper get`, group inputs by field and use one `in` query per field, for example:

```bash
ansa query run --inline 'type: paper
where: {citekey: {in: [key1, key2]}}' --fields citekey,doi,title,year
```

Match results back to inputs explicitly. `in` does not preserve order or report misses. Older `doi` equality is literal: a spelling mismatch is inconclusive. A failed request is not a miss. Use `ansa search "…" --type paper --limit 10` for fragments. Before any mutation, confirm the UUID, citekey and title; ask about ambiguous or fuzzy matches.

`paper import` accepts DOI, arXiv, PDF or BibTeX sources according to the deployed flags. Reuse `paper_id` and `paper_ids` for new papers; inspect `skipped`, `warnings` and `pdf_fetch`. A skipped duplicate may require an exact lookup. Do not import again just to get an ID.

## Compact responses

`--fields` projects named properties inside `properties`; add `--brief` to flatten them alongside `id` and `type` without node timestamps or provenance. Omit `--brief` if a property collides with an identity or membership key. Neighbors still wrap `edge` and `node`. CLI node and paper reads, queries, neighbors and collection member reads omit `_raw`, `embedding` and **`text`** by default. Name heavy keys explicitly (e.g. `--fields title,pdf,text,text_status`) or use `--full`. HTTP defaults to full nodes; pass `summary=true` or `fields=…`. Never use a partial response as a replacement update.

## Public PDF handling

Best-effort PDF discovery uses legitimate public sources such as Unpaywall, publisher/Crossref links, OpenAlex, Europe PMC, arXiv, and bioRxiv/medRxiv. Do not use Sci-Hub or similar sources.

Import responses may distinguish:

- `fetched` — a public candidate was retrieved and validated.
- `no_candidates` — no eligible public candidate was found.
- `all_failed` — candidates existed but failed retrieval or validation.

When available, candidate source, tier, version, license, and attempted-source records explain provenance and failure. Metadata import can succeed even when PDF retrieval fails. User-supplied PDFs remain the appropriate fallback.

PDF and extracted-text properties are commonly `file_ref` records. Fetch their bytes through the paper plugin's storage/client methods; do not treat the property dictionary as document content.

## Scratchpads and notes

`ansa paper scratchpad <UUID>` prints the QLMRI markdown. HTTP `GET /api/papers/{paper_id}/scratchpad` and `client.get_scratchpad(uuid)` return an object with `body`. A first read can create a heading-only stub. Review existing content and obtain permission before overwriting it with `ansa paper set-scratchpad <UUID> --body-file PATH` (`-` for stdin). Read back and verify the body.

A general note is a node whose body is file-backed. `GET /api/notes/{note_id}` returns note metadata plus a top-level `body` string. There is no `/api/notes/{id}/body` or `/api/nodes/{id}/body` route.

Notes attached to a node are listed at `GET /api/nodes/{node_id}/notes`. In rendered markdown, link graph nodes as `[label](/nodes/<uuid>)`.

## Collections and themes

Collections group nodes through membership edges. A literature theme uses:

- a `collection` with `properties.kind = "theme"`;
- paper membership represented by `in_collection` edges;
- one synthesis `note` attached to the collection through `note_of`.

`collection show` previews at most 20 members. Use `ansa collection members <UUID> --fields citekey,title,year --brief` for the whole set. The collection membership is authoritative. Do not duplicate the member list inside the synthesis body. Updating a theme normally updates the existing synthesis note rather than creating another note.

## Citations and related work

Paper citation extraction materializes `cites` edges for resolvable references. DOI-bearing references not yet represented as papers may appear as `cite_candidate` nodes. Semantic similarity and citation adjacency answer different questions: similarity compares indexed text/embeddings, while citation neighbors follow graph edges.

`ansa paper similar <UUID> --limit 10` and `search` include `id`, `title`, `citekey` and `year` when available. Read those directly rather than fetching each hit. If an older server only returns IDs, batch the metadata lookup. Use runtime command discovery for current citation extraction, reconciliation, and neighbor flags. Do not reconstruct citation graphs manually when ANSA already exposes the relationships.

## Maintenance guidance

ANSA applies database migrations through its service lifecycle. Operational maintenance includes metadata verification, citekey review, PDF backfill, enrichment, citation reconciliation, storage garbage collection, and FTS rebuilds.

Identity-changing operations require review:

- Run bulk verification and rekey operations in dry-run mode first.
- Treat implausible proposed citekey changes as evidence of a bad metadata match.
- Investigate the matched DOI/title/authors before accepting a rekey.
- Do not run a real bulk rekey merely because the command completed successfully.

Use `ansa paper ... --help`, `ansa fts --help`, and `/api/commands` for current maintenance syntax. Rebuild FTS only when status or observed search behavior indicates stale indexing. Storage garbage collection should be inspected before pruning.

## Limits and failure reporting

Do not invent HTTP endpoints or undocumented response fields. If the CLI/API cannot answer a task cleanly, finish any safe portion of the user's task, then report the missing operation as a concrete ANSA feature request. Implementation changes belong in `~/repos/ansa-kg/`, not in a workflow skill.
