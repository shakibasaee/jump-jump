# Day 7 — Exercise Definition and Plugin Framework

**Status:** Complete  
**Date:** 2026-07-29

## Delivered

- Immutable, strict, versioned exercise configuration models.
- Safe TOML definitions with no executable expressions.
- Required landmarks, phases, transitions, conditions, metrics, and tags.
- Validation for identifiers, uniqueness, phase references, and graph integrity.
- Conversion from application configuration to stable domain metadata.
- Deterministic single-file and directory loaders with contextual errors.
- Duplicate-safe exercise registry.
- Fresh analyzer construction through a typed factory strategy.
- Runtime verification that factories return matching analyzers.
- Immutable, sorted exercise catalog.
- Third-party discovery through the `fitness_coach.exercises` Python entry-point
  group.
- A validated vertical-jump definition ready for Day 8 migration.

## Extension workflow

Adding an exercise requires:

1. Add a TOML definition under the packaged `resources/exercises/` directory,
   configure an external definition directory, or install a plugin package.
2. Implement an `ExerciseAnalyzer` for its temporal behavior.
3. Register the definition and factory from plugin code.

The core registry, pipeline, and existing exercise implementations do not need
modification. A Day 7 acceptance test registers a new exercise entirely from
test code and successfully creates independent analyzer instances.

## Configuration safety

- Unknown keys are rejected.
- Identifiers use lower-case snake case.
- TOML contains data only; arbitrary Python expressions are never evaluated.
- Every transition references configured phases and has at least one condition.
- Exercise, phase, metric, landmark, and tag duplicates are rejected.
- Configuration errors preserve their source path through exception chaining.

## Plugin packaging

Third-party packages expose a callable under this entry-point group:

```toml
[project.entry-points."fitness_coach.exercises"]
my_exercises = "my_package.plugin:register_exercises"
```

The callable receives an `ExerciseRegistry` and registers definitions plus
factories. Plugins are loaded in deterministic entry-point-name order.

## Deferred behavior

- Day 8 implements the vertical-jump analyzer and registers its factory.
- Day 9 adds squat through the same extension seam.
- Day 10 turns declarative conditions into the reusable coaching rule engine.
- Hot reload and untrusted remote plugin execution are intentionally unsupported.

## Day 8 readiness

Day 8 can implement calibration and jump phases as a plugin without changing
the registry or domain contracts. Its deterministic landmark fixtures will
characterize the original README behavior.
