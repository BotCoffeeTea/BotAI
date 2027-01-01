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


def test_orchestrator_resumes_failed_task_from_persisted_checkpoint(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(AgentRegistry(), store)
    task = Task("resume-1", "Resume plan")
    plan = ExecutionPlan(
        "resume-1",
        (PlanStep("first", "First"), PlanStep("second", "Second", ("first",))),
    )
    orchestrator.enqueue(task, plan)

    def fail_second(step: PlanStep) -> None:
        if step.id == "second":
            raise RuntimeError("temporary failure")

    with pytest.raises(RuntimeError):
        orchestrator.execute_task("resume-1", fail_second)

    resumed: list[str] = []
    orchestrator.execute_task("resume-1", lambda step: resumed.append(step.id), resume=True)

    record = orchestrator.get_task_record("resume-1")
    assert resumed == ["second"]
    assert record["task"]["status"] == TaskStatus.COMPLETED.value
    assert record["execution"]["attempts"] == 2
    assert record["execution"]["failed_step"] is None
    assert "error_type" not in record["execution"]


def test_orchestrator_requires_explicit_resume_for_interrupted_task(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(AgentRegistry(), store)
    orchestrator.enqueue(
        Task("resume-2", "Interrupted plan"),
        ExecutionPlan("resume-2", (PlanStep("step", "Step"),)),
    )
    data = store.load()
    data["tasks"]["resume-2"]["task"]["status"] = TaskStatus.RUNNING.value
    store.save(data)

    with pytest.raises(ValueError, match="cannot run"):
        orchestrator.execute_task("resume-2", lambda step: None)

    orchestrator.execute_task("resume-2", lambda step: None, resume=True)
    assert orchestrator.get_task_record("resume-2")["task"]["status"] == TaskStatus.COMPLETED.value


def test_orchestrator_rejects_invalid_resume_checkpoint(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(AgentRegistry(), store)
    orchestrator.enqueue(
        Task("resume-3", "Invalid checkpoint"),
        ExecutionPlan("resume-3", (PlanStep("first", "First"),)),
    )
    data = store.load()
    data["tasks"]["resume-3"]["task"]["status"] = TaskStatus.FAILED.value
    data["tasks"]["resume-3"]["execution"]["completed_steps"] = ["unknown"]
    store.save(data)

    with pytest.raises(ValueError, match="invalid completed step IDs"):
        orchestrator.execute_task("resume-3", lambda step: None, resume=True)



@pytest.mark.parametrize(
    ("record", "message"),
    [
        (None, "task record must be an object"),
        ({}, "task record task must be an object"),
        ({"task": {}, "plan": [], "execution": {}}, "task record plan must be an object"),
        ({"task": {}, "plan": {}, "execution": []}, "task record execution must be an object"),
    ],
)
def test_orchestrator_rejects_malformed_persisted_records(
    tmp_path: Path, record: object, message: str
) -> None:
    store = StateStore(tmp_path / "state.json")
    store.save({"tasks": {"broken": record}})
    orchestrator = Orchestrator(AgentRegistry(), store)

    with pytest.raises(ValueError, match=message):
        orchestrator.execute_task("broken", lambda step: None, resume=True)


def test_orchestrator_rejects_non_object_task_collection(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state.json")
    store.save({"tasks": []})
    orchestrator = Orchestrator(AgentRegistry(), store)

    with pytest.raises(ValueError, match="state tasks must be an object"):
        orchestrator.execute_task("missing", lambda step: None)


def test_orchestrator_rejects_malformed_step_and_attempt_count(tmp_path: Path) -> None:
    store = StateStore(tmp_path / "state.json")
    orchestrator = Orchestrator(AgentRegistry(), store)
    orchestrator.enqueue(
        Task("malformed-step", "Malformed step"),
        ExecutionPlan("malformed-step", (PlanStep("s1", "Step"),)),
    )
    data = store.load()
    data["tasks"]["malformed-step"]["plan"]["steps"][0] = "not-an-object"
    store.save(data)

    with pytest.raises(ValueError, match="plan step must be an object"):
        orchestrator.execute_task("malformed-step", lambda step: None)

    data = store.load()
    data["tasks"]["malformed-step"]["plan"]["steps"] = [
        {"id": "s1", "description": "Step", "depends_on": []}
    ]
    data["tasks"]["malformed-step"]["execution"]["attempts"] = True
    store.save(data)

    with pytest.raises(ValueError, match="attempts must be a non-negative integer"):
        orchestrator.execute_task("malformed-step", lambda step: None)


def test_orchestrator_runs_independent_steps_with_bounded_scheduler(tmp_path: Path) -> None:
    from threading import Barrier

    barrier = Barrier(2)
    orchestrator = Orchestrator(
        AgentRegistry(),
        StateStore(tmp_path / "parallel-state.json"),
        scheduler=Scheduler(max_workers=2),
    )
    orchestrator.enqueue(
        Task("parallel-1", "Run independent work"),
        ExecutionPlan(
            "parallel-1",
            (PlanStep("left", "Left"), PlanStep("right", "Right")),
        ),
    )
    executed: list[str] = []

    def execute(step: PlanStep) -> None:
        barrier.wait(timeout=3)
        executed.append(step.id)

    orchestrator.execute_task("parallel-1", execute)

    assert set(executed) == {"left", "right"}
    record = orchestrator.get_task_record("parallel-1")
    assert set(record["execution"]["completed_steps"]) == {"left", "right"}
    assert record["task"]["status"] == TaskStatus.COMPLETED.value


def test_orchestrator_persists_successful_steps_when_parallel_peer_fails(
    tmp_path: Path,
) -> None:
    orchestrator = Orchestrator(
        AgentRegistry(),
        StateStore(tmp_path / "parallel-failure-state.json"),
        scheduler=Scheduler(max_workers=2),
    )
    orchestrator.enqueue(
        Task("parallel-2", "Partial failure"),
        ExecutionPlan(
            "parallel-2",
            (PlanStep("success", "Successful"), PlanStep("failure", "Failing")),
        ),
    )

    def execute(step: PlanStep) -> None:
        if step.id == "failure":
            raise RuntimeError("parallel step failed")

    with pytest.raises(RuntimeError, match="parallel step failed"):
        orchestrator.execute_task("parallel-2", execute)

    record = orchestrator.get_task_record("parallel-2")
    assert record["task"]["status"] == TaskStatus.FAILED.value
    assert record["execution"]["completed_steps"] == ["success"]
    assert record["execution"]["failed_step"] == "failure"

def test_concurrent_task_execution_preserves_each_tasks_checkpoints(tmp_path: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    state_path = tmp_path / "shared-execution-state.json"
    setup = Orchestrator(AgentRegistry(), StateStore(state_path))
    for task_id in ("concurrent-a", "concurrent-b"):
        setup.enqueue(
            Task(task_id, task_id),
            ExecutionPlan(
                task_id,
                (PlanStep("step-1", "First step"), PlanStep("step-2", "Second step")),
            ),
        )

    start_handlers = Barrier(2)
    orchestrators = [
        Orchestrator(AgentRegistry(), StateStore(state_path)),
        Orchestrator(AgentRegistry(), StateStore(state_path)),
    ]

    def run(orchestrator: Orchestrator, task_id: str) -> None:
        def execute(step: PlanStep) -> None:
            if step.id == "step-1":
                start_handlers.wait(timeout=3)

        orchestrator.execute_task(task_id, execute)

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(run, orchestrator, task_id)
            for orchestrator, task_id in zip(
                orchestrators, ("concurrent-a", "concurrent-b"), strict=True
            )
        ]
        for future in futures:
            future.result(timeout=5)

    final_state = StateStore(state_path).load()
    for task_id in ("concurrent-a", "concurrent-b"):
        record = final_state["tasks"][task_id]
        assert record["task"]["status"] == TaskStatus.COMPLETED.value
        assert record["execution"]["completed_steps"] == ["step-1", "step-2"]
        assert record["execution"]["attempts"] == 1

def test_concurrent_resume_cannot_execute_same_task_twice(tmp_path: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    state_path = tmp_path / "same-task-state.json"
    first = Orchestrator(AgentRegistry(), StateStore(state_path))
    second = Orchestrator(AgentRegistry(), StateStore(state_path))
    first.enqueue(
        Task("same-task", "Run once"),
        ExecutionPlan("same-task", (PlanStep("step", "Only step"),)),
    )
    handler_started = Event()
    release_handler = Event()
    calls: list[str] = []

    def execute(step: PlanStep) -> None:
        calls.append(step.id)
        handler_started.set()
        assert release_handler.wait(timeout=3)

    with ThreadPoolExecutor(max_workers=2) as pool:
        running = pool.submit(first.execute_task, "same-task", execute)
        assert handler_started.wait(timeout=3)
        duplicate = pool.submit(
            second.execute_task, "same-task", lambda step: calls.append("duplicate"), resume=True
        )
        release_handler.set()
        running.result(timeout=5)
        with pytest.raises(ValueError, match="cannot run"):
            duplicate.result(timeout=5)

    assert calls == ["step"]
    record = first.get_task_record("same-task")
    assert record["task"]["status"] == TaskStatus.COMPLETED.value
    assert record["execution"]["attempts"] == 1




def test_task_lock_is_released_after_execution_error(tmp_path: Path) -> None:
    state_path = tmp_path / "lock-release-state.json"
    first = Orchestrator(AgentRegistry(), StateStore(state_path))
    second = Orchestrator(AgentRegistry(), StateStore(state_path))
    first.enqueue(
        Task("lock-release", "Retry after failure"),
        ExecutionPlan("lock-release", (PlanStep("step", "Retryable step"),)),
    )

    def fail(step: PlanStep) -> None:
        raise RuntimeError("temporary failure")

    with pytest.raises(RuntimeError, match="temporary failure"):
        first.execute_task("lock-release", fail)

    executed: list[str] = []
    second.execute_task(
        "lock-release", lambda step: executed.append(step.id), resume=True
    )

    assert executed == ["step"]
    record = second.get_task_record("lock-release")
    assert record["task"]["status"] == TaskStatus.COMPLETED.value
    assert record["execution"]["attempts"] == 2
