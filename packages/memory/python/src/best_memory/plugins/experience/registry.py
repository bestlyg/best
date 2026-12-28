"""执行经验插件的配置注册。"""

from ...runtime import EmptyConfig
from .actions import (
    ActionExampleConfig, ActionExampleCurator, ActionObservationExpander, ActionObservationExpansionConfig,
    ActionTraceRecorder,
)
from .completion import ActionCompletion, ActionCompletionConfig
from .composition import ActionExampleComposer, ActionExampleCompositionConfig, ActionExampleTraceComposer
from .feedback import EvidenceFeedback
from .feedback_lessons import FeedbackLessonConfig, FeedbackLessonProcessor
from .lessons import ActionLessonCurator, ActionObservationConfig, ObservedActionLessonProcessor
from .skill_window import (
    ActiveSkillRetrievalConfig,
    ActiveSkillRetriever,
    WindowedActionSkillConfig,
    WindowedActionSkillProcessor,
)


def register_experience(registry):
    """登记轨迹、反馈写入、行动样例和经验整理。"""
    registry.add("action.lesson", "curator", EmptyConfig, lambda cfg, model: ActionLessonCurator(model), ("model",))
    registry.add("action.observed_lesson.processor", "processor", ActionObservationConfig,
                 ObservedActionLessonProcessor, ("model",))
    registry.add("action.skill_window.processor", "processor", WindowedActionSkillConfig,
                 WindowedActionSkillProcessor, ("model",))
    registry.add("action.skills.active", "retriever", ActiveSkillRetrievalConfig,
                 ActiveSkillRetriever, ("store",))
    registry.add("action.trace", "action_recorder", EmptyConfig, lambda cfg: ActionTraceRecorder())
    registry.add("action.complete", "execution_memory", ActionCompletionConfig, ActionCompletion, ("recorder",))
    registry.add("action.example.curate", "curator", ActionExampleConfig, ActionExampleCurator, ("store",))
    registry.add("action.example.replace_sources", "composer", ActionExampleCompositionConfig,
                 lambda cfg, delegate: ActionExampleComposer(
                     delegate, replace_sources=True, max_examples=cfg.max_examples,
                     max_background_chars=cfg.max_background_chars,
                     max_skills=cfg.max_skills,
                     max_background_chars_with_skills=cfg.max_background_chars_with_skills,
                     rank_by_score=cfg.rank_by_score,
                     allow_direct_insert=cfg.allow_direct_insert,
                 ), ("delegate",))
    registry.add("action.example.replace_trace", "composer", EmptyConfig,
                 lambda cfg, delegate, store: ActionExampleTraceComposer(delegate, store), ("delegate", "store"))
    registry.add("action.example.keep_sources", "composer", ActionExampleCompositionConfig,
                 lambda cfg, delegate: ActionExampleComposer(
                     delegate, replace_sources=False, max_examples=cfg.max_examples,
                     max_background_chars=cfg.max_background_chars,
                     max_skills=cfg.max_skills,
                     max_background_chars_with_skills=cfg.max_background_chars_with_skills,
                     rank_by_score=cfg.rank_by_score,
                     allow_direct_insert=cfg.allow_direct_insert,
                 ), ("delegate",))
    registry.add("action.observations.expand", "expander", ActionObservationExpansionConfig,
                 ActionObservationExpander, ("store",))
    registry.add("evidence.feedback", "feedback", EmptyConfig, lambda cfg: EvidenceFeedback())
    registry.add("feedback.lesson.processor", "processor", FeedbackLessonConfig, FeedbackLessonProcessor, ("model",))
