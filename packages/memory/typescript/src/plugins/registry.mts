import { mkdirSync } from "node:fs";
import { DirectoryVolume, MemoryVolume, VolumeCapabilities } from "best-vfs";
import {
  ContextualChunker,
  MeasuredChunker,
  SlidingTextChunker,
  WholeTextChunker,
  type Chunker,
} from "../chunking.mjs";
import {
  BestRankFusion,
  InterleavedRankFusion,
  ReciprocalRankFusion,
  RelativeScoreFusion,
  type CandidateFusion,
} from "../fusion.mjs";
import { SpaceRef, nonempty } from "../models.mjs";
import type {
  EmbeddingModel,
  EvidenceComposer,
  EvidenceExpander,
  ExcerptLocator,
  LexicalLocator,
  MemoryCurator,
  MemoryFileStore,
  Model,
  ObservationApplicability,
  OverflowStrategy,
  PairScorer,
  PassageFeatures,
  PassageFilter,
  PassageMeter,
  Ranker,
  RecallPlanner,
  RecallRouting,
  Retriever,
  RevisionSelector,
  SourceReviewer,
  SpanContext,
  SpanSelector,
  SupportSelector,
  FactPredicateMap,
  FactResolver,
  FactSubjectResolver,
  SummaryGrouping,
  VectorIndex,
  ClaimQueryPlanner,
  CompositionPolicy,
} from "../ports.mjs";
import { InlineSourceProvider } from "../sources.mjs";
import { SQLiteSemanticStore } from "../storage.mjs";
import { InMemoryVectorIndex, SQLiteVectorIndex } from "../vectors.mjs";
import { VolumeMemoryFileStore } from "../vfs.mjs";
import type { PluginRegistry } from "../runtime.mjs";
import {
  AdaptiveRouting,
  BalancedGrouping,
  BudgetedSupportSelector,
  IntervalSchedulerFactory,
  TreeConsolidator,
  TypePolicy,
  opt,
  validateAllowedKeys,
} from "./common.mjs";
import {
  LocalDirectoryProvider,
  MarkdownIndexRenderer,
  RecursiveUnion,
  SQLDirectoryProvider,
  SourceQualifiedName,
  SummaryIndexRenderer,
  ViewService,
  type DirectoryProvider,
} from "./views.mjs";
import {
  BigramFeatures,
  BudgetRanker,
  CrossEncoderRanker,
  CrossEncoderSpanSelector,
  EmbeddingPairScorer,
  IndexedSourceRetriever,
  LexicalRetriever,
  MatchExcerpt,
  MeasuredQueryEmbedding,
  MeasuredQueryRetriever,
  ModelEligibilityPolicy,
  ModelEvidenceRanker,
  ModelPlanner,
  ModelQueryRetriever,
  NeighborhoodRanker,
  OverviewRetriever,
  ProximityPlanner,
  QueryExcerpt,
  SQLiteFTSRetriever,
  SemanticClaimRetriever,
  SemanticSceneExpander,
  SentenceSpanContext,
  SentenceWindowLocator,
  SessionCrossEncoderRanker,
  SourceLineageExpander,
  SourceProjectionRanker,
  TermFeatures,
  TermWindowLocator,
  VectorRetriever,
  WindowedPairScorer,
  WordWindowLocator,
  AdjacentSourceExpander,
  RequestExpander,
  AllSpansSelector,
  AnchorSpanSelector,
  CompactSpanSelector,
  CoverageSpanSelector,
  WholeFirstSpanSelector,
} from "./retrieval-base.mjs";
import {
  BeforeSectionFilter,
  CrossEncoderPassageFilter,
  JsonFieldFilter,
  JsonFirstLineFilter,
  LexicalWindowFilter,
  LinkedPassageFilter,
  LongSourcePassageFilter,
  ModelPassageFilter,
  RelevantSectionFilter,
  SourceFallbackPassageFilter,
  SessionOrderedFilter,
  SupportingPassageFilter,
  TransitionOverlapFilter,
} from "./passages.mjs";
import {
  AdjacentSwapComposer,
  AnchorComposer,
  BoundaryComposer,
  BudgetComposer,
  CoverageCompositionPolicy,
  DensityComposer,
  EvidenceUtilityComposer,
  ExcerptFallbackComposer,
  IndexProcessor,
  InteractionOrderComposer,
  JsonRecordComposer,
  LineageOrderComposer,
  MeasuredComposer,
  NeighborComposer,
  ObservationComposer,
  OmitLayersComposer,
  OrderedEvidenceRecall,
  OverflowExcerpt,
  PairComposer,
  PairedUtilityComposer,
  PreferredRepresentationComposer,
  QueryOverlapComposer,
  RebalanceComposer,
  RecallPipeline,
  RecencyOrderComposer,
  RemainderComposer,
  RetainedNeighborComposer,
  ScoredNeighborComposer,
  SessionCohesionComposer,
  SessionComposer,
  SourceProjectionComposer,
  SpeakerPairRankComposer,
  VerbatimCoverageComposer,
} from "./composers.mjs";
import {
  BatchModelCurator,
  BatchModelReviewer,
  CurateProcessor,
  EpisodeReviewer,
  EvidenceCurator,
  ModelReviewer,
  RequestCriteriaReviewer,
  ReviewProcessor,
  SemanticEpisodeReviewer,
  SemanticEpisodeWindowProcessor,
  SemanticSceneCurator,
  SemanticSceneRepairProcessor,
  WindowProcessor,
} from "./formation.mjs";
import {
  EvidenceChainReader,
  ExplicitCorrections,
  FactCorrectionCurator,
  FactCorrectionExpander,
  FactPathRecall,
  type FactPathProposalProvider,
  FactPredicates,
  FactQuestionPlanner,
  FactReader,
  FactResolutionComposer,
  IndexedFactPaths,
  LatestEffective,
  ModelFactReviewer,
  ProfileEvolutionCurator,
  ProfileRelationSelector,
  ProfileReviewer,
  ProfileUpdateExpander,
  RankedFactPathFallback,
  RowFactReviewer,
  SceneProfileCurator,
  SpeakerSubjects,
} from "./facts.mjs";
import {
  ActionCompletion,
  ActionExampleComposer,
  ActionExampleCurator,
  ActionExampleTraceComposer,
  ActionLessonCurator,
  ActionObservationExpander,
  ActionTraceRecorder,
  ActiveSkillRetriever,
  EvidenceFeedback,
  FeedbackLessonProcessor,
  ObservedActionLessonProcessor,
  WindowedActionSkillProcessor,
} from "./experience.mjs";

const vectorOptions = (allowed: readonly string[]) => (raw: Record<string, unknown>) => {
  for (const key of Object.keys(raw)) {
    if (!allowed.includes(key)) throw Error("Unknown vector index option: " + key);
  }
  if (raw.max_chunks_per_ref !== undefined &&
      (typeof raw.max_chunks_per_ref !== "number" || !Number.isSafeInteger(raw.max_chunks_per_ref) || raw.max_chunks_per_ref < 1))
    throw Error("max_chunks_per_ref must be a positive integer");
  if (raw.path !== undefined && (typeof raw.path !== "string" || !raw.path))
    throw Error("path must be a nonempty string");
  return raw;
};
const passthrough = (raw: Record<string, unknown>) => raw;
const empty = (raw: Record<string, unknown>) => {
  if (Object.keys(raw).length) throw Error("Unexpected plugin option");
  return raw;
};
const location = (raw: Record<string, unknown>) => {
  if (Object.keys(raw).some((k) => k !== "path"))
    throw Error("Unexpected path option");
  nonempty(raw.path);
  return raw.path;
};

export function registerCorePlugins(registry: PluginRegistry): PluginRegistry {
  return registry
    .register(
      { pluginId: "memory.store", port: "storage", validate: empty },
      () => new SQLiteSemanticStore(),
    )
    .register(
      { pluginId: "sqlite.store", port: "storage", validate: location },
      (path) => new SQLiteSemanticStore(path),
    )
    .register(
      { pluginId: "memory.files", port: "files", validate: empty },
      () =>
        new VolumeMemoryFileStore(
          new MemoryVolume(
            {},
            { capabilities: new VolumeCapabilities({ create: true }) },
          ),
        ),
    )
    .register(
      { pluginId: "local.files", port: "files", validate: location },
      (path) => {
        mkdirSync(path, { recursive: true, mode: 0o700 });
        return new VolumeMemoryFileStore(
          new DirectoryVolume(path, {
            capabilities: new VolumeCapabilities({ create: true }),
          }),
        );
      },
    )
    .register(
      { pluginId: "inline.source", port: "source", validate: empty },
      () => new InlineSourceProvider(),
    )
    .register(
      { pluginId: "interval.scheduler", port: "scheduler", validate: passthrough },
      (cfg) =>
        new IntervalSchedulerFactory(
          opt<number>(cfg, "interval_seconds", 30),
        ),
    );
}

export function registerBuiltinPlugins(registry: PluginRegistry): PluginRegistry {
  registerCorePlugins(registry);

  // Consolidation & dependency policy
  registry
    .register(
      { pluginId: "balanced.groups", port: "summary_grouping", validate: empty },
      () => new BalancedGrouping(),
    )
    .register(
      {
        pluginId: "tree.summary",
        port: "consolidator",
        validate: passthrough,
        requires: ["model"],
        optional: ["grouping"],
      },
      (cfg, deps) =>
        new TreeConsolidator(
          {
            generation: opt<string>(cfg, "generation", "v1"),
            fanout: opt<number>(cfg, "fanout", 4),
            maxInputChars: opt<number>(cfg, "max_input_chars", 16000),
            subject: opt<string | undefined>(cfg, "subject", undefined),
            guidance: opt<string | undefined>(cfg, "guidance", undefined),
            nodeTargetChars: opt<number | undefined>(
              cfg,
              "node_target_chars",
              undefined,
            ),
          },
          deps.model as Model,
          deps.grouping as SummaryGrouping | undefined,
        ),
    )
    .register(
      { pluginId: "types.policy", port: "dependency_policy", validate: passthrough },
      (cfg) =>
        new TypePolicy(
          opt<Record<string, string[]>>(cfg, "allowed_parents", {}),
        ),
    );

  // Views (7)
  registry
    .register(
      { pluginId: "sql.directory", port: "directory", validate: empty, requires: ["store"] },
      (_, deps) => new SQLDirectoryProvider(deps.store as SQLiteSemanticStore),
    )
    .register(
      { pluginId: "local.directory", port: "directory", validate: passthrough },
      (cfg) => {
        const roots = opt<{ tenant_id: string; space_id: string; path: string }[]>(
          cfg,
          "roots",
          [],
        ).map((r) => ({
          space: new SpaceRef(r.tenant_id, r.space_id),
          path: r.path,
        }));
        return new LocalDirectoryProvider(
          roots,
          opt<number>(cfg, "max_bytes", 1024 * 1024),
        );
      },
    )
    .register(
      { pluginId: "recursive.union", port: "merge", validate: empty },
      () => new RecursiveUnion(),
    )
    .register(
      { pluginId: "source.qualified", port: "conflicts", validate: empty },
      () => new SourceQualifiedName(),
    )
    .register(
      {
        pluginId: "summary.index",
        port: "renderer",
        validate: passthrough,
        requires: ["model"],
      },
      (cfg, deps) =>
        new SummaryIndexRenderer(
          deps.model as Model,
          opt<number>(cfg, "max_entries", 50),
        ),
    )
    .register(
      { pluginId: "markdown.index", port: "renderer", validate: empty },
      () => new MarkdownIndexRenderer(),
    )
    .register(
      {
        pluginId: "view.service",
        port: "view",
        validate: empty,
        requires: ["strategy", "providers"],
        optional: ["merge", "conflicts", "renderer"],
        many: ["providers"],
      },
      (_, deps) =>
        new ViewService(
          deps.strategy as never,
          deps.providers as DirectoryProvider[],
          deps.merge as RecursiveUnion | undefined,
          deps.conflicts as SourceQualifiedName | undefined,
          deps.renderer as MarkdownIndexRenderer | SummaryIndexRenderer | undefined,
        ),
    );

  // Experience (11)
  registry
    .register(
      { pluginId: "action.lesson", port: "curator", validate: empty, requires: ["model"] },
      (_, deps) => new ActionLessonCurator(deps.model as Model),
    )
    .register(
      {
        pluginId: "action.observed_lesson.processor",
        port: "processor",
        validate: passthrough,
        requires: ["model"],
      },
      (cfg, deps) =>
        new ObservedActionLessonProcessor(deps.model as Model, {
          requireReceipts: opt<boolean>(cfg, "require_receipts", false),
        }),
    )
    .register(
      { pluginId: "action.trace", port: "action_recorder", validate: empty },
      () => new ActionTraceRecorder(),
    )
    .register(
      {
        pluginId: "action.complete",
        port: "execution_memory",
        validate: passthrough,
        requires: ["recorder"],
      },
      (cfg, deps) =>
        new ActionCompletion(
          deps.recorder as ActionTraceRecorder,
          opt<string[]>(cfg, "processors", []),
        ),
    )
    .register(
      {
        pluginId: "action.example.curate",
        port: "curator",
        validate: passthrough,
        requires: ["store"],
      },
      (cfg, deps) =>
        new ActionExampleCurator(deps.store as SQLiteSemanticStore, {
          outcomeClaim: opt<string>(cfg, "outcome_claim", "execution.succeeded"),
          fromTrace: opt<boolean>(cfg, "from_trace", true),
          compactRequest: opt<boolean>(cfg, "compact_request", false),
        }),
    )
    .register(
      {
        pluginId: "action.example.replace_sources",
        port: "composer",
        validate: passthrough,
        requires: ["delegate"],
      },
      (cfg, deps) =>
        new ActionExampleComposer(deps.delegate as EvidenceComposer, {
          replaceSources: true,
          maxExamples: opt<number>(cfg, "max_examples", 2),
          maxSkills: opt<number>(cfg, "max_skills", 0),
          maxBackgroundCharsWithSkills: opt<number | null>(
            cfg,
            "max_background_chars_with_skills",
            null,
          ),
          maxBackgroundSources: opt<number | null>(cfg, "max_background_sources", null),
          rankByScore: opt<boolean>(cfg, "rank_by_score", false),
          allowDirectInsert: opt<boolean>(
            cfg,
            "allow_direct_insert",
            false,
          ),
        }),
    )
    .register(
      {
        pluginId: "action.example.replace_trace",
        port: "composer",
        validate: empty,
        requires: ["delegate", "store"],
      },
      (_, deps) =>
        new ActionExampleTraceComposer(
          deps.delegate as EvidenceComposer,
          deps.store as SQLiteSemanticStore,
        ),
    )
    .register(
      {
        pluginId: "action.example.keep_sources",
        port: "composer",
        validate: passthrough,
        requires: ["delegate"],
      },
      (cfg, deps) =>
        new ActionExampleComposer(deps.delegate as EvidenceComposer, {
          replaceSources: false,
          maxExamples: opt<number>(cfg, "max_examples", 2),
          maxSkills: opt<number>(cfg, "max_skills", 0),
          maxBackgroundCharsWithSkills: opt<number | null>(
            cfg,
            "max_background_chars_with_skills",
            null,
          ),
          rankByScore: opt<boolean>(cfg, "rank_by_score", false),
          allowDirectInsert: opt<boolean>(
            cfg,
            "allow_direct_insert",
            false,
          ),
        }),
    )
    .register(
      {
        pluginId: "action.skill_window.processor",
        port: "processor",
        validate: passthrough,
        requires: ["model"],
      },
      (cfg, deps) =>
        new WindowedActionSkillProcessor(deps.model as Model, {
          windowSize: opt<number>(cfg, "window_size", 5),
          maxSkills: opt<number>(cfg, "max_skills", 3),
          maxTraceChars: opt<number>(cfg, "max_trace_chars", 1600),
          maxObservationChars: opt<number>(
            cfg,
            "max_observation_chars",
            140,
          ),
          maxSkillChars: opt<number>(cfg, "max_skill_chars", 900),
          retainTraceTail: opt<boolean>(cfg, "retain_trace_tail", false),
          distributeTraceSteps: opt<boolean>(cfg, "distribute_trace_steps", false),
          useObservationPrefix: opt<boolean>(cfg, "use_observation_prefix", false),
          useSpareObservationBudget: opt<boolean>(cfg, "use_spare_observation_budget", false),
          requireOutcome: opt<boolean>(cfg, "require_outcome", true),
        }),
    )
    .register(
      {
        pluginId: "action.skills.active",
        port: "retriever",
        validate: passthrough,
        requires: ["store"],
      },
      (cfg, deps) =>
        new ActiveSkillRetriever(deps.store as SQLiteSemanticStore, {
          maxSkills: opt<number>(cfg, "max_skills", 3),
          baseScore: opt<number>(cfg, "base_score", 0.65),
        }),
    )
    .register(
      {
        pluginId: "action.observations.expand",
        port: "expander",
        validate: passthrough,
        requires: ["store"],
      },
      (cfg, deps) =>
        new ActionObservationExpander(
          deps.store as SQLiteSemanticStore,
          opt<number>(cfg, "max_observations", 8),
        ),
    )
    .register(
      { pluginId: "evidence.feedback", port: "feedback", validate: empty },
      () => new EvidenceFeedback(),
    )
    .register(
      {
        pluginId: "feedback.lesson.processor",
        port: "processor",
        validate: passthrough,
        requires: ["model"],
      },
      (cfg, deps) =>
        new FeedbackLessonProcessor(deps.model as Model, {
          minFailures: opt<number>(cfg, "min_failures", 1),
        }),
    );

  // Facts & Profile (21)
  registry
    .register(
      { pluginId: "fact.speaker.subject", port: "fact_subject", validate: passthrough },
      (cfg) =>
        new SpeakerSubjects(
          opt<Record<string, string>>(cfg, "mapping", {}),
        ),
    )
    .register(
      {
        pluginId: "fact.model.review",
        port: "reviewer",
        validate: passthrough,
        requires: ["model"],
        optional: ["subjects"],
      },
      (cfg, deps) =>
        new ModelFactReviewer(deps.model as Model, {
          predicates: opt<string[] | undefined>(cfg, "predicates", undefined),
          subjects: deps.subjects as FactSubjectResolver | undefined,
        }),
    )
    .register(
      {
        pluginId: "profile.evolution",
        port: "curator",
        validate: passthrough,
        requires: ["model"],
      },
      (cfg, deps) =>
        new ProfileEvolutionCurator(deps.model as Model, {
          indexParentLinks: opt<boolean>(cfg, "index_parent_links", false),
        }),
    )
    .register(
      {
        pluginId: "semantic.scene.profile",
        port: "curator",
        validate: passthrough,
        requires: ["store", "model"],
      },
      (_, deps) =>
        new SceneProfileCurator(
          deps.store as SQLiteSemanticStore,
          deps.model as Model,
        ),
    )
    .register(
      {
        pluginId: "profile.updates.expand",
        port: "expander",
        validate: passthrough,
        requires: ["store"],
      },
      (cfg, deps) =>
        new ProfileUpdateExpander(deps.store as SQLiteSemanticStore, {
          sourceAnchors: opt<number>(cfg, "source_anchors", 0),
        }),
    )
    .register(
      {
        pluginId: "profile.relation.review",
        port: "revision_selector",
        validate: empty,
        requires: ["model"],
      },
      (_, deps) => new ProfileRelationSelector(deps.model as Model),
    )
    .register(
      {
        pluginId: "profile.review",
        port: "reviewer",
        validate: passthrough,
        requires: ["model"],
      },
      (cfg, deps) =>
        new ProfileReviewer(deps.model as Model, {
          connectionId: opt<string | undefined>(cfg, "connection_id", undefined),
          speaker: opt<string | undefined>(cfg, "speaker", undefined),
          predicates: opt<string[] | undefined>(cfg, "predicates", undefined),
          conditionKeys: opt<string[] | undefined>(cfg, "condition_keys", undefined),
        }),
    )
    .register(
      {
        pluginId: "profile.span.review",
        port: "reviewer",
        validate: passthrough,
        requires: ["model"],
      },
      (cfg, deps) =>
        new ProfileReviewer(deps.model as Model, {
          connectionId: opt<string | undefined>(cfg, "connection_id", undefined),
          speaker: opt<string | undefined>(cfg, "speaker", undefined),
          predicates: opt<string[] | undefined>(cfg, "predicates", undefined),
          conditionKeys: opt<string[] | undefined>(cfg, "condition_keys", undefined),
          extractSpans: true,
        }),
    )
    .register(
      {
        pluginId: "fact.row.review",
        port: "reviewer",
        validate: passthrough,
        requires: ["store"],
      },
      (cfg, deps) =>
        new RowFactReviewer(deps.store as SQLiteSemanticStore, {
          subjectField: opt<string>(cfg, "subject_field", "subject"),
          predicateField: opt<string>(cfg, "predicate_field", "predicate"),
          valueField: opt<string>(cfg, "value_field", "value"),
        }),
    )
    .register(
      {
        pluginId: "evidence.chain",
        port: "chain_reader",
        validate: passthrough,
        requires: ["model"],
      },
      (cfg, deps) =>
        new EvidenceChainReader(
          deps.model as Model,
          opt<number>(cfg, "max_hops", 3),
        ),
    )
    .register(
      { pluginId: "fact.predicates", port: "fact_predicates", validate: passthrough },
      (cfg) =>
        new FactPredicates(
          opt<Record<string, string[]>>(cfg, "aliases", {}),
        ),
    )
    .register(
      {
        pluginId: "fact.corrections.expand",
        port: "expander",
        validate: passthrough,
        requires: ["store"],
        optional: ["predicates"],
      },
      (_, deps) =>
        new FactCorrectionExpander(
          deps.store as SQLiteSemanticStore,
          deps.predicates as FactPredicateMap | undefined,
        ),
    )
    .register(
      {
        pluginId: "fact.corrections.curate",
        port: "curator",
        validate: passthrough,
        requires: ["store", "model"],
      },
      (_, deps) =>
        new FactCorrectionCurator(
          deps.store as SQLiteSemanticStore,
          deps.model as Model,
        ),
    )
    .register(
      { pluginId: "fact.corrections", port: "resolver", validate: empty },
      () => new ExplicitCorrections(),
    )
    .register(
      { pluginId: "fact.latest", port: "resolver", validate: passthrough },
      (cfg) =>
        new LatestEffective(
          opt<boolean>(cfg, "fallback_to_recorded_at", true),
          opt<string[] | undefined>(cfg, "predicates", undefined),
        ),
    )
    .register(
      {
        pluginId: "fact.reader",
        port: "facts",
        validate: empty,
        requires: ["resolver"],
        optional: ["predicates"],
      },
      (_, deps) =>
        new FactReader(
          deps.resolver as FactResolver,
          deps.predicates as FactPredicateMap | undefined,
        ),
    )
    .register(
      {
        pluginId: "fact.question",
        port: "fact_question",
        validate: passthrough,
        requires: ["model"],
      },
      (cfg, deps) =>
        new FactQuestionPlanner(
          deps.model as Model,
          opt<number>(cfg, "max_plans", 3),
          opt<Record<string, string>>(cfg, "predicates", {}),
          opt<number>(cfg, "max_hops", 4),
        ),
    )
    .register(
      {
        pluginId: "fact.path.index",
        port: "processor",
        validate: passthrough,
        requires: ["store"],
      },
      (cfg, deps) =>
        new IndexedFactPaths(
          deps.store as SQLiteSemanticStore,
          opt<number>(cfg, "max_hops", 2),
        ),
    )
    .register(
      {
        pluginId: "fact.path.rank_fallback",
        port: "fact_path_fallback",
        validate: passthrough,
        requires: ["proposals", "scorer"],
      },
      (cfg, deps) =>
        new RankedFactPathFallback(
          deps.proposals as FactPathProposalProvider,
          deps.scorer as PairScorer,
          opt<number>(cfg, "max_proposals", 32),
          opt<number>(cfg, "max_scoring_chars", 2048),
        ),
    )
    .register(
      {
        pluginId: "fact.path.recall",
        port: "recall",
        validate: passthrough,
        requires: ["planner", "reader", "delegate"],
        optional: ["anchors", "continuation", "fallback"],
      },
      (cfg, deps) =>
        new FactPathRecall(
          deps.planner as FactQuestionPlanner,
          deps.reader as FactReader,
          deps.delegate as RecallPipeline,
          {
            anchors: deps.anchors,
            continuation: deps.continuation,
            fallback: deps.fallback as RankedFactPathFallback | undefined,
            timeoutSeconds: opt<number>(cfg, "timeout_seconds", 2),
          },
        ),
    )
    .register(
      {
        pluginId: "fact.resolve.compose",
        port: "composer",
        validate: empty,
        requires: ["store", "resolver", "delegate"],
        optional: ["predicates"],
      },
      (_, deps) =>
        new FactResolutionComposer(
          deps.store as SQLiteSemanticStore,
          deps.resolver as FactResolver,
          deps.delegate as EvidenceComposer,
          deps.predicates as FactPredicateMap | undefined,
        ),
    );

  // Formation (14)
  registry
    .register(
      {
        pluginId: "batch.model.review",
        port: "reviewer",
        validate: passthrough,
        requires: ["store", "model"],
      },
      (cfg, deps) =>
        new BatchModelReviewer(
          deps.store as SQLiteSemanticStore,
          deps.model as Model,
          {
            batchChars: opt<number>(cfg, "batch_chars", 16000),
            preserveSourceSpans: opt<boolean>(cfg, "preserve_source_spans", false),
            citationMode: opt<"quote" | "segment">(cfg, "citation_mode", "quote"),
            truncationSplitDepth: opt<number>(cfg, "truncation_split_depth", 0),
          },
        ),
    )
    .register(
      {
        pluginId: "episode.review",
        port: "reviewer",
        validate: empty,
        requires: ["store"],
      },
      (_, deps) => new EpisodeReviewer(deps.store as SQLiteSemanticStore),
    )
    .register(
      {
        pluginId: "semantic.episode.review",
        port: "reviewer",
        validate: passthrough,
        requires: ["store", "model"],
      },
      (cfg, deps) =>
        new SemanticEpisodeReviewer(
          deps.store as SQLiteSemanticStore,
          deps.model as Model,
          { batchChars: opt<number>(cfg, "batch_chars", 16000) },
        ),
    )
    .register(
      {
        pluginId: "request.criteria.review",
        port: "reviewer",
        validate: passthrough,
        requires: ["store", "model"],
      },
      (cfg, deps) =>
        new RequestCriteriaReviewer(
          deps.store as SQLiteSemanticStore,
          deps.model as Model,
          {
            speakers: opt<string[]>(cfg, "speakers", ["user"]),
            batchChars: opt<number>(cfg, "batch_chars", 16000),
            truncationSplitDepth: opt<number>(cfg, "truncation_split_depth", 0),
          },
        ),
    )
    .register(
      {
        pluginId: "semantic.scene.curate",
        port: "curator",
        validate: passthrough,
        requires: ["model"],
      },
      (cfg, deps) =>
        new SemanticSceneCurator(deps.model as Model, {
          maxEventsPerScene: opt<number>(cfg, "max_events_per_scene", 12),
        }),
    )
    .register(
      { pluginId: "semantic.scene.repair", port: "processor", validate: empty },
      () => new SemanticSceneRepairProcessor(),
    )
    .register(
      {
        pluginId: "model.review",
        port: "reviewer",
        validate: empty,
        requires: ["store", "model"],
      },
      (_, deps) =>
        new ModelReviewer(deps.store as SQLiteSemanticStore, deps.model as Model),
    )
    .register(
      { pluginId: "support.budget", port: "support_selector", validate: passthrough },
      (cfg) =>
        new BudgetedSupportSelector(
          opt<number>(cfg, "max_chars", 4000),
          opt<number>(cfg, "max_items", 12),
        ),
    )
    .register(
      {
        pluginId: "evidence.curate",
        port: "curator",
        validate: passthrough,
        requires: ["store", "model"],
        optional: ["support_selector"],
      },
      (cfg, deps) =>
        new EvidenceCurator(
          deps.store as SQLiteSemanticStore,
          deps.model as Model,
          {
            transitions: opt<Record<string, string> | undefined>(
              cfg,
              "transitions",
              undefined,
            ),
            outcomeClaim: opt<string | undefined>(cfg, "outcome_claim", undefined),
            failureLayer: opt<string | undefined>(cfg, "failure_layer", undefined),
            allowRevisions: opt<boolean>(cfg, "allow_revisions", true),
            includeRelatedSupport: opt<boolean>(
              cfg,
              "include_related_support",
              true,
            ),
            maxRevisionTargetChars: opt<number | undefined>(
              cfg,
              "max_revision_target_chars",
              undefined,
            ),
          },
          deps.support_selector as SupportSelector | undefined,
        ),
    )
    .register(
      {
        pluginId: "batch.model.curate",
        port: "curator",
        validate: passthrough,
        requires: ["store", "model"],
      },
      (cfg, deps) =>
        new BatchModelCurator(
          deps.store as SQLiteSemanticStore,
          deps.model as Model,
          { batchChars: opt<number>(cfg, "batch_chars", 16000) },
        ),
    )
    .register(
      {
        pluginId: "window.processor",
        port: "processor",
        validate: passthrough,
        optional: ["reviewer"],
      },
      (cfg, deps) =>
        new WindowProcessor(
          (deps.reviewer as SourceReviewer | undefined) ?? {
            review: () => [],
          },
          opt<number>(cfg, "size", 4),
        ),
    )
    .register(
      {
        pluginId: "semantic.window.processor",
        port: "processor",
        validate: passthrough,
        requires: ["reviewer"],
      },
      (cfg, deps) =>
        new SemanticEpisodeWindowProcessor(deps.reviewer as SourceReviewer, {
          size: opt<number>(cfg, "size", 4),
          boundaryDecisions: opt<boolean>(cfg, "boundary_decisions", false),
        }),
    )
    .register(
      {
        pluginId: "review.processor",
        port: "processor",
        validate: passthrough,
        requires: ["reviewer"],
        optional: ["routing"],
      },
      (cfg, deps) =>
        new ReviewProcessor(deps.reviewer as SourceReviewer, {
          maxParallelGroups: opt<number>(cfg, "max_parallel_groups", 1),
          maxEventsPerCommit: opt<number | undefined>(
            cfg,
            "max_events_per_commit",
            undefined,
          ),
          routing: deps.routing as RecallRouting | undefined,
        }),
    )
    .register(
      {
        pluginId: "curate.processor",
        port: "processor",
        validate: empty,
        requires: ["curator"],
        optional: ["related", "revision_selector"],
      },
      (_, deps) =>
        new CurateProcessor(
          deps.curator as MemoryCurator,
          deps.revision_selector as RevisionSelector | undefined,
        ),
    );

  // Retrieval (97)
  registry
    .register(
      {
        pluginId: "ordered_evidence.recall",
        port: "recall",
        validate: passthrough,
        requires: ["provider", "delegate"],
      },
      (cfg, deps) =>
        new OrderedEvidenceRecall(
          deps.provider as Retriever,
          deps.delegate as RecallPipeline,
          opt<number>(cfg, "max_items", 40),
        ),
    )
    .register(
      {
        pluginId: "overview.ordered",
        port: "retriever",
        validate: passthrough,
        requires: ["store"],
      },
      (cfg, deps) =>
        new OverviewRetriever(
          deps.store as SQLiteSemanticStore,
          opt<number>(cfg, "max_items", 40),
        ),
    )
    .register(
      { pluginId: "term.window", port: "locator", validate: empty },
      () => new TermWindowLocator(),
    )
    .register(
      { pluginId: "word.window", port: "locator", validate: empty },
      () => new WordWindowLocator(),
    )
    .register(
      { pluginId: "sentence.window", port: "locator", validate: empty },
      () => new SentenceWindowLocator(),
    )
    .register(
      {
        pluginId: "lexical.bm25",
        port: "retriever",
        validate: passthrough,
        requires: ["store"],
        optional: ["files", "locator", "features"],
      },
      (cfg, deps) =>
        new LexicalRetriever(deps.store as SQLiteSemanticStore, {
          layers: opt<string[] | undefined>(cfg, "layers", undefined),
          includeSources: opt<boolean>(cfg, "include_sources", true),
          spanChars: opt<number | undefined>(cfg, "span_chars", undefined),
          spanOverlap: opt<number>(cfg, "span_overlap", 0),
          maxSpansPerRef: opt<number>(cfg, "max_spans_per_ref", 1),
          scoringUnit: opt<"document" | "passage">(cfg, "scoring_unit", "document"),
          memoryTitleOnly: opt<boolean>(cfg, "memory_title_only", false),
          includeSpeaker: opt<boolean>(cfg, "include_speaker", false),
          files: deps.files as MemoryFileStore | undefined,
          locator: deps.locator as LexicalLocator | undefined,
          features: deps.features as PassageFeatures | undefined,
        }),
    )
    .register(
      {
        pluginId: "speaker.bm25",
        port: "retriever",
        validate: passthrough,
        requires: ["store"],
        optional: ["files", "locator"],
      },
      (cfg, deps) =>
        new LexicalRetriever(deps.store as SQLiteSemanticStore, {
          layers: opt<string[] | undefined>(cfg, "layers", undefined),
          includeSources: opt<boolean>(cfg, "include_sources", true),
          includeSpeaker: true,
          files: deps.files as MemoryFileStore | undefined,
          locator: deps.locator as LexicalLocator | undefined,
        }),
    )
    .register(
      { pluginId: "sqlite.fts", port: "retriever", validate: empty, requires: ["store"] },
      (_, deps) => new SQLiteFTSRetriever(deps.store as SQLiteSemanticStore),
    )
    .register(
      { pluginId: "sqlite.timeline", port: "retriever", validate: empty, requires: ["store"] },
      (_, deps) => new IndexedSourceRetriever(deps.store as SQLiteSemanticStore),
    )
    .register(
      { pluginId: "memory.vector", port: "vectors", validate: vectorOptions(["max_chunks_per_ref"]) },
      (cfg) =>
        new InMemoryVectorIndex(
          opt<number>(cfg, "max_chunks_per_ref", 64),
        ),
    )
    .register(
      { pluginId: "sqlite.vector", port: "vectors", validate: vectorOptions(["path", "max_chunks_per_ref", "namespace"]) },
      (cfg) =>
        new SQLiteVectorIndex(
          opt<string>(cfg, "path", ":memory:"),
          opt<number>(cfg, "max_chunks_per_ref", 64),
          opt<string>(cfg, "namespace", ""),
        ),
    )
    .register(
      {
        pluginId: "vector.search",
        port: "retriever",
        validate: passthrough,
        requires: ["index", "embedding"],
      },
      (cfg, deps) =>
        new VectorRetriever(
          deps.index as VectorIndex,
          deps.embedding as EmbeddingModel,
          {
            projectMatches: opt<boolean>(cfg, "project_matches", true),
            queryTimeoutSeconds: opt<number | undefined>(
              cfg,
              "query_timeout_seconds",
              undefined,
            ),
          },
        ),
    )
    .register(
      { pluginId: "rrf.fusion", port: "fusion", validate: passthrough },
      (cfg) =>
        new ReciprocalRankFusion(
          opt<number>(cfg, "k", 60),
          opt<boolean>(cfg, "merge_channel_spans", false),
        ),
    )
    .register(
      { pluginId: "relative.fusion", port: "fusion", validate: empty },
      () => new RelativeScoreFusion(),
    )
    .register(
      { pluginId: "best_rank.fusion", port: "fusion", validate: passthrough },
      (cfg) =>
        new BestRankFusion(
          opt<number>(cfg, "k", 60),
          opt<boolean>(cfg, "merge_channel_spans", false),
        ),
    )
    .register(
      { pluginId: "interleave.fusion", port: "fusion", validate: passthrough },
      (cfg) =>
        new InterleavedRankFusion(
          opt<number>(cfg, "k", 60),
          opt<boolean>(cfg, "merge_channel_spans", false),
        ),
    )
    .register(
      { pluginId: "whole_text.chunk", port: "chunker", validate: empty },
      () => new WholeTextChunker(),
    )
    .register(
      {
        pluginId: "measured.chunk",
        port: "chunker",
        validate: empty,
        requires: ["delegate", "meter"],
      },
      (_, deps) => {
        const meter = deps.meter as PassageMeter | ((text: string) => boolean);
        return new MeasuredChunker(
          deps.delegate as Chunker,
          typeof meter === "function" ? meter : (t) => meter.fits(t),
        );
      },
    )
    .register(
      {
        pluginId: "measured.query",
        port: "embedding",
        validate: passthrough,
        requires: ["embedding", "meter"],
      },
      (cfg, deps) =>
        new MeasuredQueryEmbedding(
          deps.embedding as EmbeddingModel,
          deps.meter as PassageMeter,
          opt<number>(cfg, "max_parts", 8),
        ),
    )
    .register(
      {
        pluginId: "measured_query.search",
        port: "retriever",
        validate: passthrough,
        requires: ["retriever", "meter"],
        optional: ["fusion"],
      },
      (cfg, deps) =>
        new MeasuredQueryRetriever(
          deps.retriever as Retriever,
          deps.meter as PassageMeter,
          deps.fusion as CandidateFusion | undefined,
          opt<number>(cfg, "max_parts", 8),
        ),
    )
    .register(
      { pluginId: "sliding_text.chunk", port: "chunker", validate: passthrough },
      (cfg) =>
        new SlidingTextChunker(
          opt<number>(cfg, "max_chars", 1000),
          opt<number>(cfg, "overlap", 200),
        ),
    )
    .register(
      {
        pluginId: "contextual.chunk",
        port: "chunker",
        validate: empty,
        requires: ["chunker"],
      },
      (_, deps) => new ContextualChunker(deps.chunker as Chunker),
    )
    .register(
      {
        pluginId: "transition.overlap",
        port: "passage_filter",
        validate: passthrough,
        requires: ["store"],
      },
      (cfg, deps) =>
        new TransitionOverlapFilter(
          deps.store as SQLiteSemanticStore,
          opt<string>(cfg, "field", "state"),
        ),
    )
    .register(
      { pluginId: "before.section", port: "passage_filter", validate: passthrough },
      (cfg) => new BeforeSectionFilter(opt<string>(cfg, "heading", "##")),
    )
    .register(
      {
        pluginId: "lexical_window.passages",
        port: "passage_filter",
        validate: passthrough,
        requires: ["locator"],
      },
      (cfg, deps) =>
        new LexicalWindowFilter(deps.locator as LexicalLocator, {
          maxChars: opt<number>(cfg, "max_chars", 800),
          maxWindows: opt<number>(cfg, "max_windows", 1),
          connectionIds: opt<string[] | undefined>(cfg, "connection_ids", undefined),
        }),
    )
    .register(
      { pluginId: "relevant.section", port: "passage_filter", validate: passthrough },
      (cfg) => {
        const boundary = opt<"heading" | "paragraph">(cfg, "boundary", "heading");
        const heading = opt<string | undefined>(cfg, "heading", boundary === "heading" ? "##" : undefined);
        return new RelevantSectionFilter(heading, {
          boundary,
          connectionIds: opt<string[] | undefined>(cfg, "connection_ids", undefined),
          maxSections: opt<number>(cfg, "max_sections", 1),
          scoring: opt<"presence" | "bm25">(cfg, "scoring", "presence"),
        });
      },
    )
    .register(
      {
        pluginId: "source_fallback.passages",
        port: "passage_filter",
        validate: empty,
        requires: ["primary", "fallback"],
      },
      (_, deps) => new SourceFallbackPassageFilter(deps.primary as PassageFilter, deps.fallback as PassageFilter),
    )
    .register(
      { pluginId: "json.fields", port: "passage_filter", validate: passthrough },
      (cfg) =>
        new JsonFieldFilter(opt<string[]>(cfg, "fields", []), {
          connectionIds: opt<string[] | undefined>(cfg, "connection_ids", undefined),
        }),
    )
    .register(
      { pluginId: "json.first_line", port: "passage_filter", validate: passthrough },
      (cfg) =>
        new JsonFirstLineFilter(opt<string>(cfg, "field", "content"), {
          includeFields: opt<string[] | undefined>(cfg, "include_fields", undefined),
          connectionIds: opt<string[] | undefined>(cfg, "connection_ids", undefined),
        }),
    )
    .register(
      { pluginId: "all.spans", port: "span_selector", validate: empty },
      () => new AllSpansSelector(),
    )
    .register(
      {
        pluginId: "cross_encoder.passages",
        port: "passage_filter",
        validate: passthrough,
        requires: ["scorer"],
        optional: ["candidate_filter"],
      },
      (cfg, deps) =>
        new CrossEncoderPassageFilter(
          {
            maxPairs: opt<number>(cfg, "max_pairs", 64),
            maxPassages: opt<number>(cfg, "max_passages", 12),
            overflowPrefilter: opt<boolean>(cfg, "overflow_prefilter", true),
            timeoutSeconds: opt<number | undefined>(cfg, "timeout_seconds", undefined),
            minTopScore: opt<number | undefined>(cfg, "min_top_score", undefined),
            minScoreMargin: opt<number | undefined>(cfg, "min_score_margin", undefined),
            maxCutoffScore: opt<number | undefined>(cfg, "max_cutoff_score", undefined),
            expandBeforeChars: opt<number>(cfg, "expand_before_chars", 0),
            expandAfterChars: opt<number>(cfg, "expand_after_chars", 0),
            expandMinUnitChars: opt<number>(cfg, "expand_min_unit_chars", 0),
            improveQueryCoverage: opt<boolean>(cfg, "improve_query_coverage", false),
          },
          deps.scorer as PairScorer,
          deps.candidate_filter as PassageFilter | undefined,
        ),
    )
    .register(
      {
        pluginId: "model.passages",
        port: "passage_filter",
        validate: passthrough,
        requires: ["model"],
      },
      (cfg, deps) =>
        new ModelPassageFilter(deps.model as Model, {
          maxChars: opt<number>(cfg, "max_chars", 16000),
          maxBatches: opt<number>(cfg, "max_batches", 1),
        }),
    )
    .register(
      { pluginId: "terms.features", port: "passage_features", validate: empty },
      () => new TermFeatures(),
    )
    .register(
      { pluginId: "bigram.features", port: "passage_features", validate: empty },
      () => new BigramFeatures(),
    )
    .register(
      {
        pluginId: "long_source.passages",
        port: "passage_filter",
        validate: passthrough,
        requires: ["delegate"],
      },
      (cfg, deps) =>
        new LongSourcePassageFilter(
          {
            minChars: opt<number>(cfg, "min_chars", 4096),
            lengthBasis: opt<"available" | "source">(cfg, "length_basis", "available"),
            sourceSpeakers: opt<string[] | undefined>(cfg, "source_speakers", undefined),
            preserveLeading: opt<number>(cfg, "preserve_leading", 0),
            maxSources: opt<number | undefined>(cfg, "max_sources", undefined),
            minSources: opt<number>(cfg, "min_sources", 1),
          },
          deps.delegate as PassageFilter,
        ),
    )
    .register(
      {
        pluginId: "linked.passages",
        port: "passage_filter",
        validate: passthrough,
        optional: ["anchor_filter", "feedback_filter", "features", "link_scorer", "path_scorer"],
      },
      (cfg, deps) =>
        new LinkedPassageFilter(
          {
            anchors: opt<number>(cfg, "anchors", 8),
            links: opt<number>(cfg, "links", 16),
            hops: opt<number>(cfg, "hops", 1),
            diversifyLinks: opt<boolean>(cfg, "diversify_links", false),
            rrfK: opt<number>(cfg, "rrf_k", 60),
            diversifyAnchors: opt<boolean>(cfg, "diversify_anchors", false),
            diversifyLinkOrigins: opt<boolean>(cfg, "diversify_link_origins", false),
            lineContextChars: opt<number>(cfg, "line_context_chars", 0),
            maxPathPassages: opt<number | undefined>(cfg, "max_path_passages", undefined),
            pathScoreMaxChars: opt<number>(cfg, "path_score_max_chars", 0),
          },
          {
            anchorFilter: deps.anchor_filter as PassageFilter | undefined,
            feedbackFilter: deps.feedback_filter as PassageFilter | undefined,
            features: deps.features as PassageFeatures | undefined,
            linkScorer: deps.link_scorer as PairScorer | undefined,
            pathScorer: deps.path_scorer as PairScorer | undefined,
          },
        ),
    )
    .register(
      {
        pluginId: "support.passages",
        port: "passage_filter",
        validate: passthrough,
        requires: ["anchor_filter"],
        optional: ["features", "review_filter"],
      },
      (cfg, deps) =>
        new SupportingPassageFilter(deps.anchor_filter as PassageFilter, {
          extraPerAnchor: opt<number>(cfg, "extra_per_anchor", 1),
          features: deps.features as PassageFeatures | undefined,
          reviewFilter: deps.review_filter as PassageFilter | undefined,
        }),
    )
    .register(
      {
        pluginId: "session.passages",
        port: "passage_filter",
        validate: passthrough,
        requires: ["store", "delegate"],
      },
      (cfg, deps) =>
        new SessionOrderedFilter(
          deps.store as SQLiteSemanticStore,
          deps.delegate as PassageFilter,
          opt<"none" | "neighbors" | "session">(cfg, "context", "none"),
        ),
    )
    .register(
      { pluginId: "coverage.spans", port: "span_selector", validate: passthrough },
      (cfg) => new CoverageSpanSelector(opt<number>(cfg, "max_spans", 6)),
    )
    .register(
      { pluginId: "whole_first.spans", port: "span_selector", validate: passthrough },
      (cfg) => new WholeFirstSpanSelector(opt<number>(cfg, "max_spans", 6)),
    )
    .register(
      { pluginId: "compact.spans", port: "span_selector", validate: empty },
      () => new CompactSpanSelector(),
    )
    .register(
      { pluginId: "anchor.spans", port: "span_selector", validate: empty },
      () => new AnchorSpanSelector(),
    )
    .register(
      {
        pluginId: "cross_encoder.spans",
        port: "span_selector",
        validate: passthrough,
        requires: ["scorer"],
      },
      (cfg, deps) =>
        new CrossEncoderSpanSelector(
          deps.scorer as PairScorer,
          opt<number>(cfg, "max_pairs", 32),
        ),
    )
    .register(
      { pluginId: "proximity.planner", port: "planner", validate: passthrough },
      (cfg) => new ProximityPlanner(opt<number>(cfg, "max_rounds", 2)),
    )
    .register(
      {
        pluginId: "adaptive.routing",
        port: "routing",
        validate: empty,
        requires: ["overflow"],
        optional: ["vector"],
      },
      (_, deps) =>
        new AdaptiveRouting(
          deps.overflow as OverflowStrategy,
          deps.vector as Retriever | undefined,
        ),
    )
    .register(
      { pluginId: "match.excerpt", port: "excerpt", validate: empty },
      () => new MatchExcerpt(),
    )
    .register(
      { pluginId: "query.excerpt", port: "excerpt", validate: empty },
      () => new QueryExcerpt(),
    )
    .register(
      {
        pluginId: "model.planner",
        port: "planner",
        validate: passthrough,
        requires: ["model"],
        optional: ["excerpt"],
      },
      (cfg, deps) =>
        new ModelPlanner(
          deps.model as Model,
          opt<number>(cfg, "max_rounds", 2),
          opt<number>(cfg, "max_evidence_chars", 4000),
          deps.excerpt as ExcerptLocator | undefined,
        ),
    )
    .register(
      {
        pluginId: "budget.compose",
        port: "composer",
        validate: passthrough,
        optional: ["locator"],
      },
      (cfg, deps) =>
        new BudgetComposer(
          {
            coverage: opt<boolean>(cfg, "coverage", false),
            timeline: opt<boolean>(cfg, "timeline", false),
            layerLimits: opt<Record<string, number>>(cfg, "layer_limits", {}),
            balanceLayers: opt<boolean>(cfg, "balance_layers", false),
            coverageByInterval: opt<boolean>(cfg, "coverage_by_interval", false),
            countDerivedAsOriginalCoverage: opt<boolean>(
              cfg,
              "count_derived_as_original_coverage",
              true,
            ),
            fitMinChars: opt<number>(cfg, "fit_min_chars", 0),
            coverageExemptLayers: opt<string[]>(
              cfg,
              "coverage_exempt_layers",
              [],
            ),
            sourceLimit: opt<number | undefined>(cfg, "source_limit", undefined),
            sourceSpeakerBudgetPercent: opt<Record<string, number>>(
              cfg,
              "source_speaker_budget_percent",
              {},
            ),
            remainderWindowChars: opt<number>(cfg, "remainder_window_chars", 0),
            remainderLimit: opt<number>(cfg, "remainder_limit", 2),
            remainderIncludeProjected: opt<boolean>(cfg, "remainder_include_projected", false),
          },
          deps.locator as LexicalLocator | undefined,
        ),
    )
    .register(
      {
        pluginId: "verbatim_coverage.compose",
        port: "composer",
        validate: empty,
        requires: ["delegate"],
      },
      (_, deps) => new VerbatimCoverageComposer(deps.delegate as EvidenceComposer),
    )
    .register(
      { pluginId: "json.records.compose", port: "composer", validate: passthrough },
      (cfg) => new JsonRecordComposer(opt<string[]>(cfg, "fields", [])),
    )
    .register(
      {
        pluginId: "source_projection.compose",
        port: "composer",
        validate: passthrough,
        requires: ["delegate"],
      },
      (cfg, deps) =>
        new SourceProjectionComposer(
          new SourceProjectionRanker(opt<number>(cfg, "k", 60)),
          deps.delegate as EvidenceComposer,
          {
            retainDerived: opt<boolean>(cfg, "retain_derived", false),
            restoreSourceRank: opt<boolean>(cfg, "restore_source_rank", false),
            globalLineageRank: opt<boolean>(cfg, "global_lineage_rank", false),
          },
        ),
    )
    .register(
      { pluginId: "evidence_utility.compose", port: "composer", validate: passthrough },
      (cfg) =>
        new EvidenceUtilityComposer({
          coverage: opt<boolean>(cfg, "coverage", false),
          layerLimits: opt<Record<string, number>>(cfg, "layer_limits", {}),
        }),
    )
    .register(
      {
        pluginId: "paired_utility.compose",
        port: "composer",
        validate: passthrough,
        requires: ["baseline", "alternative"],
      },
      (cfg, deps) =>
        new PairedUtilityComposer(
          deps.baseline as EvidenceComposer,
          deps.alternative as EvidenceComposer,
          opt<number>(cfg, "min_gain", 0),
        ),
    )
    .register(
      {
        pluginId: "query_overlap.compose",
        port: "composer",
        validate: passthrough,
        requires: ["delegate"],
        optional: ["store"],
      },
      (cfg, deps) =>
        new QueryOverlapComposer(
          deps.delegate as EvidenceComposer,
          opt<number>(cfg, "min_overlap", 1),
        ),
    )
    .register(
      {
        pluginId: "observation.compose",
        port: "composer",
        validate: passthrough,
        requires: ["store", "delegate"],
        optional: ["applicability"],
      },
      (cfg, deps) =>
        new ObservationComposer(
          deps.store as SQLiteSemanticStore,
          deps.delegate as EvidenceComposer,
          {
            applicabilityKey: opt<string | undefined>(
              cfg,
              "applicability_key",
              undefined,
            ),
            protectPrefix: opt<number>(cfg, "protect_prefix", 0),
            applicability: deps.applicability as ObservationApplicability | undefined,
          },
        ),
    )
    .register(
      {
        pluginId: "lineage_order.compose",
        port: "composer",
        validate: empty,
        requires: ["delegate"],
      },
      (_, deps) => new LineageOrderComposer(deps.delegate as EvidenceComposer),
    )
    .register(
      {
        pluginId: "recency_order.compose",
        port: "composer",
        validate: passthrough,
        requires: ["delegate"],
      },
      (cfg, deps) =>
        new RecencyOrderComposer(
          deps.delegate as EvidenceComposer,
          opt<boolean>(cfg, "descending", true),
        ),
    )
    .register(
      {
        pluginId: "omit_layers.compose",
        port: "composer",
        validate: passthrough,
        requires: ["delegate"],
      },
      (cfg, deps) =>
        new OmitLayersComposer(
          deps.delegate as EvidenceComposer,
          opt<string[]>(cfg, "layers", []),
        ),
    )
    .register(
      {
        pluginId: "representation.compose",
        port: "composer",
        validate: passthrough,
        requires: ["delegate"],
      },
      (cfg, deps) =>
        new PreferredRepresentationComposer(
          deps.delegate as EvidenceComposer,
          opt<string>(cfg, "preferred_layer", "episode"),
        ),
    )
    .register(
      {
        pluginId: "remainder.compose",
        port: "composer",
        validate: passthrough,
        requires: ["locator"],
      },
      (cfg, deps) =>
        new RemainderComposer(
          deps.locator as LexicalLocator,
          opt<number>(cfg, "window_chars", 512),
          opt<number>(cfg, "max_windows", 2),
        ),
    )
    .register(
      { pluginId: "density.compose", port: "composer", validate: passthrough },
      () => new DensityComposer(),
    )
    .register(
      {
        pluginId: "pair.compose",
        port: "composer",
        validate: passthrough,
        requires: ["store"],
      },
      (_, deps) => new PairComposer(deps.store as SQLiteSemanticStore),
    )
    .register(
      {
        pluginId: "interaction_order.compose",
        port: "composer",
        validate: empty,
        requires: ["store", "delegate"],
      },
      (_, deps) =>
        new InteractionOrderComposer(
          deps.store as SQLiteSemanticStore,
          deps.delegate as EvidenceComposer,
        ),
    )
    .register(
      {
        pluginId: "overflow.excerpt",
        port: "overflow",
        validate: passthrough,
        requires: ["excerpt"],
      },
      (cfg, deps) =>
        new OverflowExcerpt(deps.excerpt as ExcerptLocator, {
          maxChars: opt<number>(cfg, "max_chars", 2048),
          headerChars: opt<number>(cfg, "header_chars", 0),
        }),
    )
    .register(
      {
        pluginId: "excerpt_fallback.compose",
        port: "composer",
        validate: empty,
        requires: ["delegate", "overflow"],
      },
      (_, deps) =>
        new ExcerptFallbackComposer(
          deps.delegate as EvidenceComposer,
          deps.overflow as OverflowStrategy,
        ),
    )
    .register(
      {
        pluginId: "rebalance.compose",
        port: "composer",
        validate: passthrough,
        requires: ["delegate", "excerpt"],
      },
      (cfg, deps) =>
        new RebalanceComposer(
          deps.delegate as EvidenceComposer,
          deps.excerpt as ExcerptLocator,
          opt<number>(cfg, "max_per_item_chars", 2048),
        ),
    )
    .register(
      {
        pluginId: "measured.compose",
        port: "composer",
        validate: passthrough,
        requires: ["delegate", "meter"],
      },
      (_, deps) =>
        new MeasuredComposer(
          deps.delegate as EvidenceComposer,
          deps.meter as PassageMeter,
        ),
    )
    .register(
      {
        pluginId: "session.compose",
        port: "composer",
        validate: passthrough,
        requires: ["store", "delegate"],
      },
      (cfg, deps) =>
        new SessionComposer(
          deps.store as SQLiteSemanticStore,
          deps.delegate as EvidenceComposer,
          {
            groupAdjacent: opt<boolean>(cfg, "group_adjacent", false),
            orderByTime: opt<boolean>(cfg, "order_by_time", false),
            projectedSourcesOnly: opt<boolean>(
              cfg,
              "projected_sources_only",
              false,
            ),
          },
        ),
    )
    .register(
      {
        pluginId: "session_cohesion.compose",
        port: "composer",
        validate: (raw) => {
          validateAllowedKeys(raw, ["max_sessions", "max_followups", "max_session_chars", "require_tool_result"]);
          return raw;
        },
        requires: ["store", "delegate"],
        optional: ["passthrough"],
      },
      (cfg, deps) =>
        new SessionCohesionComposer(
          deps.store as SQLiteSemanticStore,
          deps.delegate as EvidenceComposer,
          {
            maxSessions: opt<number>(cfg, "max_sessions", 8),
            maxFollowups: opt<number>(cfg, "max_followups", 6),
            maxSessionChars: opt<number>(cfg, "max_session_chars", 4096),
            requireToolResult: opt<boolean>(cfg, "require_tool_result", false),
          },
          deps.passthrough as EvidenceComposer | undefined,
        ),
    )
    .register(
      {
        pluginId: "anchor.compose",
        port: "composer",
        validate: passthrough,
        requires: ["store", "delegate"],
      },
      (_, deps) =>
        new AnchorComposer(
          deps.store as SQLiteSemanticStore,
          deps.delegate as EvidenceComposer,
        ),
    )
    .register(
      {
        pluginId: "boundary.compose",
        port: "composer",
        validate: passthrough,
        requires: ["store", "delegate"],
      },
      (_, deps) =>
        new BoundaryComposer(
          deps.store as SQLiteSemanticStore,
          deps.delegate as EvidenceComposer,
        ),
    )
    .register(
      {
        pluginId: "neighbor.compose",
        port: "composer",
        validate: passthrough,
        requires: ["store", "delegate"],
      },
      (_, deps) =>
        new NeighborComposer(
          deps.store as SQLiteSemanticStore,
          deps.delegate as EvidenceComposer,
        ),
    )
    .register(
      {
        pluginId: "adjacent_swap.compose",
        port: "composer",
        validate: passthrough,
        requires: ["store", "delegate"],
      },
      (_, deps) =>
        new AdjacentSwapComposer(
          deps.store as SQLiteSemanticStore,
          deps.delegate as EvidenceComposer,
        ),
    )
    .register(
      {
        pluginId: "speaker_pair_rank.compose",
        port: "composer",
        validate: passthrough,
        requires: ["store", "delegate"],
      },
      (_, deps) =>
        new SpeakerPairRankComposer(
          deps.store as SQLiteSemanticStore,
          deps.delegate as EvidenceComposer,
        ),
    )
    .register(
      {
        pluginId: "atomic_speaker_pair.compose",
        port: "composer",
        validate: passthrough,
        requires: ["store"],
      },
      (_, deps) => new SpeakerPairRankComposer(deps.store as SQLiteSemanticStore),
    )
    .register(
      {
        pluginId: "retained_neighbor.compose",
        port: "composer",
        validate: passthrough,
        requires: ["store"],
        optional: ["delegate"],
      },
      (cfg, deps) =>
        new RetainedNeighborComposer(
          deps.store as SQLiteSemanticStore,
          { retainPercent: opt<number>(cfg, "retain_percent", 85) },
          deps.delegate as EvidenceComposer | undefined,
        ),
    )
    .register(
      {
        pluginId: "scored_neighbor.compose",
        port: "composer",
        validate: passthrough,
        requires: ["store", "delegate", "scorer"],
      },
      (_, deps) =>
        new ScoredNeighborComposer(
          deps.store as SQLiteSemanticStore,
          deps.delegate as EvidenceComposer,
          deps.scorer as PairScorer,
        ),
    )
    .register(
      { pluginId: "budget.rank", port: "ranker", validate: empty },
      () => new BudgetRanker(),
    )
    .register(
      { pluginId: "source.projection", port: "ranker", validate: passthrough },
      (cfg) => new SourceProjectionRanker(opt<number>(cfg, "k", 60)),
    )
    .register(
      {
        pluginId: "neighborhood.rank",
        port: "ranker",
        validate: passthrough,
        requires: ["store"],
      },
      (cfg, deps) =>
        new NeighborhoodRanker(
          deps.store as SQLiteSemanticStore,
          opt<number>(cfg, "radius", 2),
        ),
    )
    .register(
      {
        pluginId: "cross_encoder.rank",
        port: "ranker",
        validate: passthrough,
        requires: ["scorer"],
      },
      (cfg, deps) =>
        new CrossEncoderRanker(deps.scorer as PairScorer, {
          maxCandidates: opt<number | undefined>(cfg, "max_candidates", undefined),
          batchSize: opt<number | undefined>(cfg, "batch_size", undefined),
          timeoutSeconds: opt<number | undefined>(cfg, "timeout_seconds", undefined),
          queryWindowChars: opt<number | undefined>(cfg, "query_window_chars", undefined),
        }),
    )
    .register(
      {
        pluginId: "embedding.scorer",
        port: "scorer",
        validate: passthrough,
        requires: ["embedding"],
      },
      (_, deps) => new EmbeddingPairScorer(deps.embedding as EmbeddingModel),
    )
    .register(
      {
        pluginId: "windowed.scorer",
        port: "scorer",
        validate: passthrough,
        requires: ["scorer"],
      },
      (cfg, deps) =>
        new WindowedPairScorer(deps.scorer as PairScorer, {
          maxChars: opt<number>(cfg, "max_chars", 800),
          overlap: opt<number>(cfg, "overlap", 160),
          maxWindowsPerText: opt<number>(cfg, "max_windows_per_text", 32),
          focusQuery: opt<boolean>(cfg, "focus_query", false),
        }),
    )
    .register(
      {
        pluginId: "contextual_cross_encoder.rank",
        port: "ranker",
        validate: passthrough,
        requires: ["scorer", "store"],
      },
      (cfg, deps) =>
        new CrossEncoderRanker(deps.scorer as PairScorer, {
          maxCandidates: opt<number | undefined>(cfg, "max_candidates", undefined),
          contextStore: deps.store as SQLiteSemanticStore,
          contextRadius: opt<number>(cfg, "context_radius", 1),
        }),
    )
    .register(
      {
        pluginId: "session_cross_encoder.rank",
        port: "ranker",
        validate: passthrough,
        requires: ["scorer", "store"],
      },
      (cfg, deps) =>
        new SessionCrossEncoderRanker(
          deps.scorer as PairScorer,
          deps.store as SQLiteSemanticStore,
          {
            maxSessions: opt<number | undefined>(cfg, "max_sessions", undefined),
            maxCharsPerSession: opt<number>(
              cfg,
              "max_chars_per_session",
              4000,
            ),
          },
        ),
    )
    .register(
      {
        pluginId: "model.query",
        port: "retriever",
        validate: passthrough,
        requires: ["retriever", "model"],
      },
      (cfg, deps) =>
        new ModelQueryRetriever(
          deps.retriever as Retriever,
          deps.model as Model,
          opt<number>(cfg, "max_queries", 3),
        ),
    )
    .register(
      {
        pluginId: "model.rank",
        port: "ranker",
        validate: passthrough,
        requires: ["model"],
      },
      (cfg, deps) =>
        new ModelEvidenceRanker(
          deps.model as Model,
          opt<number>(cfg, "max_candidates", 24),
        ),
    )
    .register(
      {
        pluginId: "semantic.claim",
        port: "retriever",
        validate: empty,
        requires: ["store", "planner"],
      },
      (_, deps) =>
        new SemanticClaimRetriever(
          deps.store as SQLiteSemanticStore,
          deps.planner as ClaimQueryPlanner,
        ),
    )
    .register(
      {
        pluginId: "source.lineage",
        port: "expander",
        validate: passthrough,
        optional: ["retriever"],
      },
      (cfg, deps) =>
        new SourceLineageExpander({
          maxRefs: opt<number | undefined>(cfg, "max_refs", undefined),
          retriever: deps.retriever as Retriever | undefined,
        }),
    )
    .register(
      { pluginId: "source.request", port: "expander", validate: empty, requires: ["store"] },
      (_, deps) => new RequestExpander(deps.store as SQLiteSemanticStore),
    )
    .register(
      {
        pluginId: "source.adjacent",
        port: "expander",
        validate: passthrough,
        requires: ["store"],
      },
      (cfg, deps) =>
        new AdjacentSourceExpander(deps.store as SQLiteSemanticStore, {
          before: opt<number>(cfg, "before", 1),
          after: opt<number>(cfg, "after", 1),
          maxAnchors: opt<number>(cfg, "max_anchors", 8),
        }),
    )
    .register(
      {
        pluginId: "semantic.scene.expand",
        port: "expander",
        validate: passthrough,
        requires: ["store"],
      },
      (cfg, deps) =>
        new SemanticSceneExpander(deps.store as SQLiteSemanticStore, {
          maxScenes: opt<number>(cfg, "max_scenes", 4),
        }),
    )
    .register(
      {
        pluginId: "model.eligibility",
        port: "eligibility",
        validate: passthrough,
        requires: ["model"],
      },
      (_, deps) => new ModelEligibilityPolicy(deps.model as Model),
    )
    .register(
      { pluginId: "sentence.context", port: "span_context", validate: empty },
      () => new SentenceSpanContext(),
    )
    .register(
      {
        pluginId: "coverage.composition_policy",
        port: "composition_policy",
        validate: passthrough,
        requires: ["composer"],
        optional: ["filters", "broad_composer", "broad_filters"],
        many: ["filters", "broad_filters"],
      },
      (cfg, deps) =>
        new CoverageCompositionPolicy(deps.composer as EvidenceComposer, {
          filters: deps.filters as PassageFilter[] | undefined,
          broadComposer: deps.broad_composer as EvidenceComposer | undefined,
          broadFilters: deps.broad_filters as PassageFilter[] | undefined,
          minCoverage: opt<number>(cfg, "min_coverage", 0.3),
        }),
    )
    .register(
      {
        pluginId: "recall.pipeline",
        port: "recall",
        validate: passthrough,
        requires: ["retrievers"],
        optional: [
          "routing",
          "ranker",
          "composer",
          "planner",
          "fusion",
          "expanders",
          "passage_filters",
          "composition_filters",
          "composition_policy",
          "delivery_filters",
          "span_selector",
          "span_context",
          "vectors",
          "embedding",
          "chunker",
          "overflow",
          "delivery_expander",
          "supplement_filters",
          "supplement_ranker",
        ],
        many: [
          "retrievers",
          "expanders",
          "passage_filters",
          "composition_filters",
          "delivery_filters",
          "supplement_filters",
        ],
      },
      (cfg, deps) =>
        new RecallPipeline({
          retrievers: deps.retrievers as Retriever[],
          routing: deps.routing as RecallRouting | undefined,
          ranker: deps.ranker as Ranker | undefined,
          composer: deps.composer as EvidenceComposer | undefined,
          planner: deps.planner as RecallPlanner | undefined,
          fusion: deps.fusion as CandidateFusion | undefined,
          expanders: deps.expanders as EvidenceExpander[] | undefined,
          passageFilters: deps.passage_filters as PassageFilter[] | undefined,
          compositionFilters: deps.composition_filters as PassageFilter[] | undefined,
          compositionPolicy: deps.composition_policy as CompositionPolicy | undefined,
          deliveryFilters: deps.delivery_filters as PassageFilter[] | undefined,
          spanSelector: deps.span_selector as SpanSelector | undefined,
          spanContext: deps.span_context as SpanContext | undefined,
          vectors: deps.vectors as VectorIndex | undefined,
          embedding: deps.embedding as EmbeddingModel | undefined,
          chunker: deps.chunker as Chunker | undefined,
          overflow: deps.overflow as OverflowStrategy | undefined,
          deliveryExpander: deps.delivery_expander as EvidenceExpander | undefined,
          supplementFilters: deps.supplement_filters as PassageFilter[] | undefined,
          supplementRanker: deps.supplement_ranker as Ranker | undefined,
          maxRounds: opt<number>(cfg, "max_rounds", 1),
          candidateFactor: opt<number>(cfg, "candidate_factor", 4),
          preferWholeSourceMatches: opt<boolean>(cfg, "prefer_whole_source_matches", false),
          matchSpanContextChars: opt<number>(cfg, "match_span_context_chars", 0),
        }),
    )
    .register(
      {
        pluginId: "index.processor",
        port: "processor",
        validate: empty,
        requires: ["recall"],
      },
      (_, deps) => new IndexProcessor(deps.recall as RecallPipeline),
    )
    .register(
      {
        pluginId: "dreaming.consolidate",
        port: "processor",
        validate: (raw) => raw,
        optional: ["model"],
      },
      (cfg, deps) =>
        new DreamingProcessor({
          model: deps.model as Model | undefined,
          minEpisodesPerTopic: opt<number>(
            cfg,
            "min_episodes_per_topic",
            3,
          ),
          maxTopics: opt<number>(cfg, "max_topics", 6),
          maxEpisodesPerRun: opt<number>(
            cfg,
            "max_episodes_per_run",
            60,
          ),
        }),
    );

  return registry;
}
import { DreamingProcessor } from "../dreaming.mjs";
