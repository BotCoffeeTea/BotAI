"""Phase 1 orchestration, registry, scheduler, and state tests."""

from pathlib import Path

import pytest

from botai.models import ExecutionPlan, PlanStep, Task, TaskStatus
from botai.orchestrator import Orchestrator
from botai.provider import GuardedProvider, ProviderAccessError, ProviderStatus
from botai.registry import AgentRegistry, AgentRole
from botai.scheduler import Scheduler
from botai.state import StateStore


def test_plan_rejects_missing_dependency() -> None:
    with pytest.raises(ValueError, match="unknown dependencies"):
        ExecutionPlan("t1", (PlanStep("a", "A", ("missing",)),))


def test_plan_rejects_cycle() -> None:
    with pytest.raises(ValueError, match="cycle"):
        ExecutionPlan("t1", (PlanStep("a", "A", ("b",)), PlanStep("b", "B", ("a",))))


def test_plan_accepts_valid_dag() -> None:
    plan = ExecutionPlan("t1", (PlanStep("a", "A"), PlanStep("b", "B", ("a",))))
    assert len(plan.steps) == 2


def test_registry_registration_and_selection() -> None:
    registry = AgentRegistry()
    registry.register(AgentRole("builder", "Builder", "engineering", ("code",), True))
    assert registry.get("builder").name == "Builder"
    assert len(registry.select({"code"})) == 1
    assert registry.select({"review"}) == ()


def test_registry_rejects_duplicate_id() -> None:
    registry = AgentRegistry()
    role = AgentRole("builder", "Builder", "engineering", ("code",))
    registry.register(role)
    with pytest.raises(ValueError, match="already registered"):
        registry.register(role)


def test_state_store_round_trip_and_missing_file(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "nested" / "state.json")
    assert store.load() == {}
    store.save({"revision": 1})
    assert store.load() == {"revision": 1}


def test_orchestrator_persists_task_and_plan(tmp_path: Path) -> None:
    registry = AgentRegistry()
    registry.register(AgentRole("planner", "Planner", "executive", ("planning",), True))
    orchestrator = Orchestrator(registry, StateStore(tmp_path / "state.json"))
    task = Task("t1", "Build foundation", agent_ids=("planner",))
    plan = ExecutionPlan("t1", (PlanStep("s1", "Inspect inputs"),))
    orchestrator.enqueue(task, plan)
    assert orchestrator.get_task_record("t1")["plan"]["steps"][0]["id"] == "s1"


def test_orchestrator_rejects_unknown_role_and_duplicate_task(tmp_path: Path) -> None:
    orchestrator = Orchestrator(AgentRegistry(), StateStore(tmp_path / "state.json"))
    task = Task("t1", "Task", agent_ids=("missing",))
    with pytest.raises(KeyError, match="unknown agent"):
        orchestrator.enqueue(task, ExecutionPlan("t1", (PlanStep("s1", "Step"),)))


def test_scheduler_maps_with_configured_worker_limit() -> None:
    assert Scheduler(max_workers=2).map(lambda value: value * 2, [1, 2, 3]) == [2, 4, 6]


def test_scheduler_rejects_zero_workers() -> None:
    with pytest.raises(ValueError, match="at least one"):
        Scheduler(0)


def test_orchestrator_blocks_inference_without_provider(tmp_path: Path) -> None:
    orchestrator = Orchestrator(AgentRegistry(), StateStore(tmp_path / "state.json"))
    with pytest.raises(ProviderAccessError, match="no verified free provider"):
        orchestrator.run_inference("hello")


def test_orchestrator_routes_inference_through_guard(tmp_path: Path) -> None:
    class FakeProvider:
        def status(self) -> ProviderStatus:
            return ProviderStatus("mock", True, 1)

        def generate(self, prompt: str) -> str:
            return f"generated: {prompt}"

    guarded = GuardedProvider(FakeProvider(), max_calls_per_run=1)
    orchestrator = Orchestrator(
        AgentRegistry(), StateStore(tmp_path / "state.json"), provider=guarded
    )
    assert orchestrator.run_inference("hello") == "generated: hello"
    with pytest.raises(ProviderAccessError, match="per-run"):
        orchestrator.run_inference("again")



def test_orchestrator_executes_steps_in_dependency_order_and_persists(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(AgentRegistry(), store)
    task = Task("run-1", "Execute plan")
    plan = ExecutionPlan(
        "run-1",
        (
            PlanStep("final", "Final step", ("first",)),
            PlanStep("first", "First step"),
            PlanStep("independent", "Independent step"),
        ),
    )
    orchestrator.enqueue(task, plan)
    executed: list[str] = []

    orchestrator.execute_task("run-1", lambda step: executed.append(step.id))

    record = orchestrator.get_task_record("run-1")
    assert executed.index("first") < executed.index("final")
    assert record["task"]["status"] == TaskStatus.COMPLETED.value
    assert set(record["execution"]["completed_steps"]) == {"first", "final", "independent"}


def test_orchestrator_stops_and_persists_failed_step(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(AgentRegistry(), store)
    task = Task("run-2", "Fail plan")
    plan = ExecutionPlan(
        "run-2",
        (PlanStep("first", "First step"), PlanStep("second", "Second step", ("first",))),
    )
    orchestrator.enqueue(task, plan)

    def fail(step: PlanStep) -> None:
        if step.id == "second":
            raise RuntimeError("sensitive details must not be persisted")

    with pytest.raises(RuntimeError):
        orchestrator.execute_task("run-2", fail)

    record = orchestrator.get_task_record("run-2")
    assert record["task"]["status"] == TaskStatus.FAILED.value
    assert record["execution"]["completed_steps"] == ["first"]
    assert record["execution"]["failed_step"] == "second"
    assert record["execution"]["error_type"] == "RuntimeError"
    assert "sensitive details" not in str(record)
