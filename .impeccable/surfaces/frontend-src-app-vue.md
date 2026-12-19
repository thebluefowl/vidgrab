---
version: 1
slug: "frontend-src-app-vue"
primary_target: "frontend/src/App.vue"
related_targets: ["frontend/src/components/JobCard.vue","frontend/src/styles.css"]
---

# Main window

Scope: the vidgrab main window (App.vue and its components, plus the settings sheet). Mode: Operate.
Audience and job: paste a link, save the video, watch the queue, open the file. Depth (formats, cookies, proxies) one click away.
Constraints: every existing API call and option kept; macOS desktop window ~880x820 (min 560x520) first, browser tab second; theme auto/light/dark setting stays.

## Direction contract

THESIS: A native-feeling Mac download manager in Liquid Glass: the videos themselves are the interface and glass controls float over them. Refuses the category default of a grey list with thin progress bars.
OWN-WORLD: Light ground #F5F6F8 (dark #111214); glass = translucent white (dark: graphite) with backdrop blur and saturation, a 1px inner highlight and a soft offset shadow, capsule radii; system blue #0A84FF actions, green #30D158 done, red #FF453A failed; SF system type with tabular figures; thumbnails (or a generated hue field from the title when none) as the backdrop of every job.
STORY: The visitor sees one floating toolbar, pastes, presses Save; the job appears as a tile whose glass lens fills with progress; finished tiles offer Play and Show file; failures say why and offer Try again.
FIRST VIEWPORT: A full-width glass capsule toolbar pinned at the top (link field, compact quality pill, quiet Check link, blue Save pill, options and settings buttons). Empty: one calm centred prompt with folder and drag hint, no empty boxes. With jobs: "Saving" as two large tiles across, "Finished" as a four-across grid; the page scrolls under the toolbar's glass.
FORM: Liquid Glass (macOS 26), grounded candidate 1 of 3 in the safer glass hand chosen by the user. seed:c1c80f6d8ebab807. Signature move: each live job's glass lens fills like liquid with its progress, a bright meniscus at the leading edge; queued and reading states shimmer.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
