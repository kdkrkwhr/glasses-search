# glasses-search

[한국어](README.ko.md) | [日本語](README.ja.md) | [简体中文](README.zh-CN.md) | [Español](README.es.md) | [Português (Brasil)](README.pt-BR.md)

An experimental client for finding website-published AI context briefs and presenting them on smart glasses. It makes page context glanceable while keeping a path to the source.


> **Status: planning only.** No runnable client, supported device or implemented brief format yet.

## How it works

| 🌐 Website | → | 📄 AI context brief | → | 👓 Smart glasses |
| --- | --- | --- | --- | --- |
| Publishes page context | | Facts, source and date | | Glanceable view |

A participating site publishes a brief for a page. The client discovers and fetches it, then presents a compact view with a source link and date when available. If no brief is available, it should say so rather than invent an answer.

## A possible use

On a neighborhood project page, a visitor could see the project name, current stage and latest notice at a glance, then open the original source for details. This is an illustration, not a live feature; other sites could publish briefs suited to their own pages.

## First milestone

| Step | Planned outcome |
| --- | --- |
| Discover | Define a versioned, discoverable brief and publish one example from a site. |
| Display | Fetch the brief and show key facts, source and date in a minimal viewer. |
| Test | Try one device or simulator; verify input, networking and display limits. |

## Design boundaries

“AI context brief” is a working term, not an adopted standard. Discovery, schema, freshness and error handling still need design. A brief should not be treated as verified current information when its date or source is missing or stale.

Device choice, SDK, permissions, connectivity, input and display constraints remain to be evaluated; compatibility is not promised. This repository is a client concept. Each participating site would publish and maintain its own context.
