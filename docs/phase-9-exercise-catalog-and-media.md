# Phase 9 - Exercise catalog and demonstration media

Phase 9 makes exercise presentation server-driven and introduces controlled,
versioned demonstration media. It is the prerequisite for adding exercises
without duplicating metadata across Python, HTML, and JavaScript.

## Scope

- Add content, camera-protocol, and demonstration-asset contracts.
- Extend the exercise catalog API without coupling media to analyzer thresholds.
- Render exercise selection, cues, and demonstrations from catalog data.
- Replace third-party hotlinks with owned or properly licensed assets.
- Split the frontend into focused modules before synchronized replay is added.

Demonstration metadata must record the exercise and protocol version, viewpoint,
duration, media type, checksum, license/consent reference, accessibility text,
poster, and optional reference-motion identifier. URLs alone are not acceptable
artifact identity.

## Product behavior

The user can inspect the correct setup, select a supported camera view, control
playback, use slow motion, and read concise cues before enabling the camera. A
failed media request must leave usable textual instruction rather than block the
workout.

## Non-goals

- Comparing the user with the video.
- Generating a universal correctness score.
- Storing user camera video.

## Exit evidence

The catalog drives all exercise cards and demonstrations, both existing
exercises have controlled media, and catalog/media behavior has schema, API, and
browser coverage. See [TODO.md](../TODO.md) for the executable checklist.

## Media publishing and replacement workflow

1. Record or create only media the project owns or has a documented license to
   distribute. Keep the source, consent/license record, and editing provenance in
   the restricted media archive; do not place personal training footage in this
   public source tree.
2. Export a browser-compatible WebM or MP4, create an accessible local poster,
   inspect duration/viewpoint, and calculate the SHA-256 checksum of the exact
   published file.
3. Add or replace the matching JSON file in `resources/content/`. Keep camera
   protocol and asset protocol versions aligned; do not add media fields to the
   analyzer TOML files.
4. Run the catalog tests and start the API. Startup verifies that every local
   asset exists and matches its recorded checksum. A mismatch is a release
   failure, not a warning.
5. Check the player with keyboard controls, reduced motion enabled, media
   failure simulation, and a screen reader. Publish only when transcript,
   license/ownership, checksum, duration, viewpoint, and protocol version are
   complete.

The included diagrams are owned, generated instructional media. They establish
the delivery and accessibility pipeline; a later replacement with filmed media
must follow the same workflow and not be labeled as a universal movement ideal.
