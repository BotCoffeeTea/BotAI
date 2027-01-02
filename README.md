# BotAI V3 — Framework phát triển phần mềm đa tác tử có kiểm soát

**BotAI** là framework Python hướng tới xây dựng hệ thống nhiều AI Agent hỗ trợ phân tích, lập kế hoạch, thực hiện tác vụ phần mềm, đánh giá chất lượng và cải tiến có kiểm soát.

Repository: [BotCoffeeTea/BotAI](https://github.com/BotCoffeeTea/BotAI)  
Phiên bản package: **3.0.0**  
Ngôn ngữ: **Python 3.12 trở lên**  
Giấy phép: **MIT**

> **Trạng thái cần hiểu đúng:** BotAI hiện cung cấp các thành phần framework, runtime một agent có bảo vệ, điều phối task, lưu trạng thái, kiểm tra chất lượng và các cổng chính sách. Đây **chưa phải** một dịch vụ AI tự trị hoàn chỉnh. Repository chưa tự tiếp nhận yêu cầu bất kỳ, tự tạo kế hoạch bằng LLM, tự chạy 24 agent, tự sửa repository, tự tạo/push PR và tự triển khai phần mềm theo một chu trình khép kín. Các thao tác đó cần ứng dụng gọi framework và tích hợp riêng, có kiểm thử và phê duyệt phù hợp.

---

## 1. Mục tiêu và nguyên tắc thiết kế

BotAI được phát triển theo hướng **governance-first**: quyền hạn, ngân sách, tính an toàn và khả năng kiểm chứng là điều kiện của quá trình thực thi, không phải phần bổ sung sau cùng.

Các nguyên tắc chính:

1. **Free-only:** không sử dụng dịch vụ AI trả phí, runner trả phí hoặc dịch vụ trả phí.
2. **Không tự bật billing:** BotAI không được phép bật thanh toán, nâng cấp tài khoản hoặc chuyển sang gói trả phí.
3. **Dừng khi không xác minh được quota miễn phí:** không có paid fallback và không tự retry khi hết hạn mức.
4. **Quyền tối thiểu:** agent không được tự sửa secrets, quyền repository hoặc cấu hình billing.
5. **Không ghi trực tiếp lên nhánh mặc định:** thay đổi mã cần thực hiện trên feature branch và đề xuất bằng Pull Request.
6. **Có kiểm tra trước khi phát hành:** quality gate, test, security check và phê duyệt của con người là các điều kiện riêng.
7. **Cải tiến dựa trên bằng chứng:** so sánh với baseline; không coi một chỉ số tăng là bằng chứng đủ để phát hành.
8. **Không phóng đại mức tự động hóa:** role definition, scheduler hay policy primitive không đồng nghĩa với một AI agent đang chạy thật.

Các giới hạn cấu hình hiện tại nằm trong `config/botai.json` và `policies/`.

---

## 2. BotAI hoạt động như thế nào?

Có thể hình dung luồng hoạt động ở cấp framework như sau:

```text
Ứng dụng gọi BotAI
       |
       v
Task + ExecutionPlan
       |
       v
Orchestrator -----> AgentRegistry
       |                  |
       |             Kiểm tra role
       v
StateStore
       |
       +----> execute_task() với handler do ứng dụng cung cấp
       |             |
       |             +--> checkpoint trạng thái từng bước
       |
       +----> run_agent() / run_task_agent()
                     |
                     v
               AgentRuntime
                     |
               Role phải enabled
                     |
                     v
               GuardedProvider
                     |
          Kiểm tra free access, quota,
          paid fallback và giới hạn lượt
                     |
                     v
             Provider được cấu hình
                     |
                     v
               Kết quả trả về
                     |
          (tuỳ chọn) ResultStore
```

Sơ đồ này mô tả những điểm nối hiện có. Nó không có nghĩa BotAI tự động gọi mọi thành phần trong sơ đồ. Ứng dụng tích hợp phải khởi tạo registry, state store, provider và gọi API tương ứng.

### 2.1. Khởi tạo và kiểm tra chính sách

Ứng dụng hoặc người vận hành tải cấu hình và chính sách. CLI có thể xác thực ba tệp chính:

- `policies/budget-policy.json`
- `policies/permissions-policy.json`
- `policies/quality-gates.json`

Nếu dữ liệu chính sách sai định dạng hoặc vi phạm ràng buộc, kiểm tra phải thất bại thay vì tự suy đoán một cấu hình an toàn.

### 2.2. Registry và 24 vai trò chuyên môn

Danh mục `agents/catalogue.json` định nghĩa **24 vai trò** trong sáu nhóm:

| Nhóm | Phạm vi |
|---|---|
| Executive & Architecture | Điều phối, kiến trúc, chiến lược kỹ thuật, phân tích yêu cầu |
| Research & Engineering | Nghiên cứu, kỹ thuật, thuật toán, dữ liệu, tích hợp |
| Product & Experience | Chiến lược sản phẩm, UI/UX, accessibility, nền tảng |
| Performance & Infrastructure | Hiệu năng, cơ sở dữ liệu, DevOps, độ tin cậy |
| Security & Quality | Red team, bảo mật, QA, kiểm toán độc lập |
| Continuous Evolution | Nợ kỹ thuật, cải tiến liên tục, quản lý phát hành |

Registry kiểm tra cấu trúc role, ID trùng lặp, capability và kiểu dữ liệu. **Tất cả 24 role trong catalogue hiện mặc định tắt** (`enabled: false`). Nạp catalogue không khởi chạy model, không tạo 24 tiến trình AI và không tự bật role.

### 2.3. Task và ExecutionPlan

Một task có:

- ID duy nhất.
- Tiêu đề và mô tả.
- Trạng thái.
- Danh sách role ID được giao (nếu có).
- Thời điểm tạo.

Một execution plan gồm các bước có ID, mô tả và danh sách phụ thuộc. Mô hình kiểm tra ID trùng, dependency không tồn tại và chu trình phụ thuộc.

Ứng dụng tạo task và plan rồi gọi `Orchestrator.enqueue()`. Orchestrator xác thực role được tham chiếu và lưu bản ghi vào StateStore.

### 2.4. Thực thi task

`Orchestrator.execute_task()` thực thi plan bằng một callback/handler do ứng dụng cung cấp. Framework:

1. Đọc và xác thực bản ghi task.
2. Kiểm tra trạng thái và các dependency.
3. Gọi handler cho từng bước hợp lệ.
4. Lưu checkpoint sau bước thành công.
5. Ghi nhận trạng thái thất bại nếu handler phát sinh lỗi.
6. Đánh dấu hoàn tất khi toàn bộ bước thành công.

Handler là mã ứng dụng đáng tin cậy. Task data không được phép tự chỉ định tên hàm Python để BotAI import hoặc gọi tuỳ ý.

**Khôi phục không tự động.** Chỉ resume khi ứng dụng gọi rõ `resume=True`. Handler cần idempotent: nếu một side effect bên ngoài đã xảy ra nhưng tiến trình dừng trước khi checkpoint được lưu, bước đó có thể được chạy lại. Framework không bảo đảm exactly-once cho side effect bên ngoài.

### 2.5. Chạy song song và workspace

Repository có các primitive riêng:

- Scheduler giới hạn số công việc chưa hoàn tất.
- ParallelExecutor chạy các lớp DAG có dependency đã sẵn sàng.
- WorkspaceManager tạo thư mục riêng cho từng task trong workspace root đã cấu hình.
- Competition engine xếp hạng candidate và kiểm tra điều kiện test/security.
- Conflict reporting nhận diện các đường dẫn bị thay đổi chung.

Policy đặt trần `max_parallel_tasks = 4`, nhưng cần phân biệt policy với worker thực tế: `Orchestrator` nếu được khởi tạo không truyền scheduler sẽ tạo `Scheduler(max_workers=1)`, vì vậy các bước sẵn sàng trong một plan chạy tuần tự theo mặc định. Muốn chạy song song, ứng dụng phải chủ động inject `Scheduler(max_workers=2..4)` (hoặc tạo bằng `Scheduler.from_policy(policy)`) khi khởi tạo Orchestrator. `ParallelExecutor` cũng là primitive riêng, không tự được Orchestrator gọi. Không nên hiểu rằng mọi task mặc định chạy song song hoặc có một hệ thống agent tự sinh code đang hoạt động. Conflict reporting không tự hợp nhất các thay đổi.

### 2.6. Inference của một specialist agent

`AgentRuntime` có thể gọi **một role đã bật** qua hàm inference do ứng dụng cung cấp. `Orchestrator.run_agent(role_id, task_prompt)` sử dụng đường inference được bảo vệ.

Các giới hạn gồm:

- Role phải tồn tại và được bật rõ ràng.
- Prompt phải hợp lệ và không vượt giới hạn ký tự.
- Kết quả phải là chuỗi không rỗng.
- Không cấp quyền thực thi shell, Python, Git hay công cụ bên ngoài cho model.
- Model output không tự động được coi là lệnh để sửa file hoặc triển khai.

Với task đã lưu, `run_task_agent_result(task_id, role_id, step_id)` kiểm tra task, role được giao và step rồi mới tạo prompt và gọi inference. API này trả kết quả; nó **không thực thi step** và không tự cập nhật tiến độ task.

### 2.7. Provider và giới hạn miễn phí

`ProviderAdapter` là hợp đồng trừu tượng cho nhà cung cấp inference. `GuardedProvider` kiểm tra trước mỗi request:

- Truy cập miễn phí đã được xác minh.
- Quota miễn phí còn lại lớn hơn 0.
- Paid fallback đang tắt.
- Ngân sách lượt gọi của BotAI chưa cạn.

Policy hiện đặt `max_calls_per_run = 20`, `max_retries = 0`, `paid_fallback = false` và yêu cầu dừng khi quota cạn. Giới hạn per-run của BotAI không thay thế quota do nhà cung cấp quản lý.

Có adapter Groq tuỳ chọn trong `botai/groq_provider.py`, nhưng **không tự khởi tạo, không tự liên hệ Groq và không được bật trong CI**. Factory `build_groq_provider()` yêu cầu ứng dụng truyền API key, model và xác nhận `free_access_confirmed=True`. Đây là xác nhận của người vận hành, không phải API tự động chứng minh tài khoản đang ở gói miễn phí. Cần kiểm tra gói và giới hạn hiện hành của tài khoản trước khi sử dụng. Không nâng cấp gói và không bật billing.

Chi tiết: [Provider Adapter](docs/PROVIDER_ADAPTER.md), [Groq Adapter](docs/GROQ_ADAPTER.md), [Free Provider Evaluation](docs/FREE_PROVIDER_EVALUATION.md).

### 2.8. Chất lượng, kiểm toán và sửa chữa có giới hạn

Các primitive chất lượng hiện có:

- `QualityGate`: chặn finding mức HIGH/CRITICAL theo mặc định và chặn khi test hoặc security check bắt buộc thất bại.
- `AdversarialAuditor`: tổng hợp findings thành audit report.
- `BoundedRepairLoop`: gọi callback sửa chữa với số lần giới hạn và điều kiện dừng.
- `ReleaseGate`: chỉ cho phép phát hành khi quality, test, security đều đạt và có phê duyệt rõ ràng.

Đây không phải scanner bảo mật tự động hay reviewer AI tự chạy trên mọi commit. Findings và kết quả scan phải do ứng dụng/tích hợp cung cấp. Kết quả quality gate đạt không chứng minh phần mềm hoàn toàn không có lỗ hổng.

### 2.9. Lưu trạng thái, memory và kết quả

- **StateStore:** lưu trạng thái task dạng JSON; có cập nhật nguyên tử và khoá phối hợp giữa tiến trình.
- **PersistentMemory:** lưu sự kiện dạng JSONL append-only trên máy chạy ứng dụng.
- **TaskAgentResultStore:** lưu kết quả agent dạng JSONL khi ứng dụng chủ động cấu hình và gọi API append.
- **CLI inspection:** chỉ đọc metadata task/kết quả, không gọi model và không thay đổi dữ liệu.

Memory hiện là lưu trữ file cục bộ, không phải hệ thống đồng bộ phân tán, không mã hoá mặc định và không có đồng bộ đa thiết bị. Không lưu API key, secrets hoặc dữ liệu cá nhân nhạy cảm trong payload.

### 2.10. Đánh giá cải tiến

`EvolutionEvaluator` so sánh metric baseline với metric candidate, hỗ trợ chiều “cao hơn tốt hơn” và “thấp hơn tốt hơn”. Candidate chỉ được khuyến nghị khi các kiểm tra đầu vào đạt và mức cải thiện vượt ngưỡng cấu hình.

Evaluator chỉ tạo quyết định/khuyến nghị. Nó không tự sửa source code, không thay cấu hình production và không tự phát hành.

---

## 3. Cài đặt

### Yêu cầu

- Python **3.12 trở lên**.
- Git.
- Kết nối mạng để clone repository và cài công cụ phát triển.
- Không cần dịch vụ AI hoặc API key để chạy kiểm tra chính sách, lint và test.

### Clone repository

```bash
git clone https://github.com/BotCoffeeTea/BotAI.git
cd BotAI
```

### Tạo môi trường ảo (khuyến nghị)

Linux/macOS:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
```

### Cài package và công cụ phát triển

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Package runtime không khai báo dependency bên ngoài. Nhóm dependency `dev` cài pytest và Ruff để phát triển/kiểm tra.

---

## 4. Cách sử dụng

### 4.1. Kiểm tra cài đặt và chính sách

```bash
python -m botai --help
python -m botai --check-policy
```

Kết quả thành công của lệnh policy có dạng:

```text
BotAI policies: valid (free-only, least-privilege, quality gates)
```

Lệnh này xác thực chính sách budget, permissions và quality gates. Nó không gọi AI provider.

### 4.2. Chạy lint và test

```bash
ruff check .
pytest
```

Có thể chạy từng bước giống CI:

```bash
python -m pip install -e ".[dev]"
ruff check .
python -m botai --check-policy
pytest
```

### 4.3. Ví dụ tạo và thực thi task bằng Python

Ví dụ dưới đây dùng handler Python do ứng dụng cung cấp. Nó **không gọi LLM**, không tự viết code và không chạy lệnh shell được sinh từ model.

```python
from pathlib import Path

from botai.models import ExecutionPlan, PlanStep, Task
from botai.orchestrator import Orchestrator
from botai.registry import AgentRegistry
from botai.state import StateStore


def execute_step(step: PlanStep) -> None:
    # Thay phần này bằng logic ứng dụng đáng tin cậy.
    print(f"Đang xử lý bước: {step.id} - {step.description}")


registry = AgentRegistry()
state = StateStore(Path(".botai/state.json"))

task = Task(
    id="demo-001",
    title="Ví dụ kiểm tra BotAI",
    description="Tạo task và thực thi hai bước tuần tự.",
)

plan = ExecutionPlan(
    task_id="demo-001",
    steps=(
        PlanStep(id="step-1", description="Kiểm tra đầu vào"),
        PlanStep(
            id="step-2",
            description="Tổng hợp kết quả",
            depends_on=("step-1",),
        ),
    ),
)

with Orchestrator(registry, state) as botai:
    botai.enqueue(task, plan)
    botai.execute_task("demo-001", execute_step)
```

Task state được ghi vào `.botai/state.json`. Nếu chạy lại ví dụ với cùng ID, enqueue sẽ báo task đã tồn tại; hãy chọn ID mới hoặc xử lý trạng thái hiện có có chủ đích.

Để resume task bị lỗi/gián đoạn, trước tiên phải kiểm tra side effect của handler. Chỉ gọi:

```python
botai.execute_task("demo-001", execute_step, resume=True)
```

khi việc chạy lại các bước chưa có checkpoint là an toàn. Handler cần idempotent.

### 4.4. Đọc danh sách task đã lưu

```bash
python -m botai --list-tasks
```

Đường dẫn mặc định là `.botai/state.json`. Có thể chỉ định file khác:

```bash
python -m botai --list-tasks --state-file ./data/state.json
```

Xem một task:

```bash
python -m botai --task-id demo-001
```

CLI chỉ hiển thị bản tóm tắt an toàn như ID, trạng thái, số bước, số bước hoàn tất, bước lỗi và số lần thử. CLI không chạy task, không resume và không sửa state.

### 4.5. Xem kết quả agent đã lưu

Kết quả chỉ tồn tại nếu ứng dụng chủ động cấu hình `TaskAgentResultStore` và gọi API lưu. CLI không tự chạy inference để tạo kết quả.

```bash
python -m botai --list-agent-results
python -m botai --result-id RECORD_UUID
python -m botai --list-agent-results --result-task-id demo-001
python -m botai --result-role-id principal-engineer --result-step-id step-1
python -m botai --list-agent-results --result-limit 25
```

File mặc định: `.botai/results.jsonl`. Có thể dùng `--result-file PATH` để chọn file khác. Bộ lọc được kết hợp theo AND. Metadata CLI không hiển thị nội dung response hoặc giá trị idempotency key.

### 4.6. Dùng registry 24 role

```python
from botai.registry import AgentRegistry

registry = AgentRegistry.from_file("agents/catalogue.json")

print("Số role:", len(registry))
for role in registry.all():
    print(role.id, role.group, role.enabled)
```

Kết quả nạp catalogue hiện có 24 role, mặc định disabled. Không được bật hàng loạt role chỉ để thử nghiệm. Muốn dùng `AgentRuntime`, ứng dụng cần chủ động bật role phù hợp theo cấu hình được kiểm soát và cung cấp hàm inference có guard.

### 4.7. Cấu hình inference Groq (tuỳ chọn, không bật mặc định)

Chỉ thực hiện phần này nếu chủ tài khoản đã tự kiểm tra rằng tài khoản/model đang dùng được phép truy cập ở gói miễn phí và còn quota. Không thêm thẻ thanh toán, không nâng cấp gói, không bật billing. Nếu không xác minh được trạng thái miễn phí, không gọi provider.

Ví dụ wiring ở cấp ứng dụng:

```python
import json
import os
from pathlib import Path

from botai.agent_runtime import AgentRuntime
from botai.provider_factory import build_groq_provider
from botai.registry import AgentRegistry, AgentRole

policy = json.loads(
    Path("policies/budget-policy.json").read_text(encoding="utf-8")
)

# Chỉ đặt biến này thành "true" sau khi chủ tài khoản tự xác minh
# gói miễn phí và model còn khả dụng. Đây không phải kiểm tra tự động.
free_confirmed = os.environ.get("BOTAI_GROQ_FREE_CONFIRMED") == "true"

provider = build_groq_provider(
    policy,
    api_key=os.environ["GROQ_API_KEY"],
    model=os.environ["BOTAI_GROQ_MODEL"],
    free_access_confirmed=free_confirmed,
)

registry = AgentRegistry()
registry.register(
    AgentRole(
        id="principal-engineer",
        name="Principal Engineer",
        group="research",
        capabilities=("implementation", "code-review"),
        enabled=True,
        responsibility="Phân tích và đưa ra đề xuất kỹ thuật.",
    )
)

runtime = AgentRuntime(registry, provider.generate)
answer = runtime.run(
    "principal-engineer",
    "Phân tích rủi ro của một thay đổi API và đề xuất cách kiểm thử.",
)
print(answer)
```

Các biến môi trường cần được cung cấp bởi môi trường chạy an toàn:

- `GROQ_API_KEY`: API key; không ghi vào source code hoặc commit.
- `BOTAI_GROQ_MODEL`: model ID đã kiểm tra còn khả dụng trong gói miễn phí.
- `BOTAI_GROQ_FREE_CONFIRMED=true`: xác nhận thủ công của người vận hành sau khi kiểm tra tài khoản.

Factory không tự đọc biến môi trường, không tự lấy secret và không xác minh gói bằng một request preflight. Nó chỉ nhận giá trị do ứng dụng truyền vào. Adapter có giới hạn request cục bộ, kiểm soát rate-limit và không tự retry/paid fallback. Giới hạn cục bộ không bảo đảm quota phía nhà cung cấp.

---

## 5. GitHub Actions và quy trình đóng góp

Workflow hiện tại: `.github/workflows/phase-0-ci.yml`.

Workflow chạy khi:

- Push lên `Main` hoặc các nhánh `foundation/**`, `maintenance/**`.
- Pull Request nhắm vào `Main`.
- Người vận hành chạy thủ công bằng `workflow_dispatch`.

Các bước CI:

1. Checkout source.
2. Cài Python 3.12.
3. Cài package và công cụ dev.
4. Build wheel và kiểm tra metadata giấy phép MIT cùng file LICENSE.
5. Chạy Ruff.
6. Chạy `python -m botai --check-policy`.
7. Chạy pytest.

### Quy trình đề xuất thay đổi

1. Đồng bộ nhánh `Main`.
2. Tạo feature branch riêng.
3. Thực hiện một thay đổi có phạm vi rõ ràng.
4. Bổ sung hoặc cập nhật test hồi quy.
5. Chạy đủ lệnh local check.
6. Push feature branch.
7. Mở Pull Request vào `Main`.
8. Đọc diff và kiểm tra CI trên **đúng head commit**.
9. Chỉ merge sau khi các cổng bắt buộc đạt và có phê duyệt cần thiết.

Không đưa secrets vào source, log, prompt, test fixture hoặc artifact. Không cấp quyền ghi Main cho agent. Không tự động merge chỉ vì CI xanh.

---

## 6. Cấu trúc repository

| Đường dẫn | Vai trò |
|---|---|
| `botai/` | Mã nguồn framework Python |
| `botai/orchestrator.py` | Điều phối task, state và inference có guard |
| `botai/agent_runtime.py` | Runtime gọi một role được bật |
| `botai/registry.py` | Registry và kiểm tra catalogue role |
| `botai/models.py` | Task, plan, step và task-agent result |
| `botai/scheduler.py`, `parallel.py` | Scheduler và thực thi DAG song song |
| `botai/workspace.py` | Workspace cục bộ theo task |
| `botai/competition.py` | So sánh/xếp hạng candidate |
| `botai/quality.py`, `audit.py` | Quality gate và audit |
| `botai/release.py` | Budget guard và release gate |
| `botai/provider.py`, `provider_factory.py` | Hợp đồng provider, guard và factory |
| `botai/groq_provider.py` | Adapter Groq opt-in |
| `botai/state.py`, `memory.py`, `result_store.py` | State, event memory và kết quả |
| `agents/catalogue.json` | 24 định nghĩa vai trò |
| `config/botai.json` | Cấu hình runtime tổng thể |
| `policies/` | Chính sách budget, permissions và quality gates |
| `schemas/` | JSON schemas cho dữ liệu |
| `docs/` | Kiến trúc, luồng thực thi, vận hành, provider và các phase |
| `tests/` | Unit test và regression test |
| `.github/workflows/` | CI workflow |

---

## 7. Cấu hình và giới hạn hiện tại

Một số giá trị trong policy hiện tại:

| Hạng mục | Giá trị |
|---|---:|
| Chế độ ngân sách | Free-only |
| Paid services | Không cho phép |
| Billing activation | Không cho phép |
| Max parallel tasks | 4 |
| Max repair attempts | 3 theo budget policy |
| Max evolution cycles | 5 |
| Max task runtime | 30 phút |
| Max AI calls per run | 20 |
| Automatic AI retries | 0 |
| Paid fallback | Tắt |
| Dừng khi hết free quota | Có |
| Role catalogue | 24, mặc định disabled |

Các giới hạn policy là cấu hình mà ứng dụng phải tuân thủ; chúng không phải phép đo tự động về quota thực tế của GitHub hoặc provider.

### Những gì đã có

- Core task, plan, dependency validation và orchestrator.
- Registry/catalogue 24 vai trò.
- Scheduler và primitive thực thi DAG song song có giới hạn.
- Workspace cục bộ theo task.
- Candidate ranking và conflict reporting.
- Quality gate, audit và bounded repair callback.
- Free-budget guard và release gate yêu cầu phê duyệt.
- JSON state, JSONL event memory và JSONL task-agent result store.
- Runtime inference cho một role thông qua provider guard.
- Adapter Groq opt-in, dùng mock trong test.
- CLI kiểm tra policy và đọc metadata task/result.
- CI lint, policy, wheel metadata và test.

### Những gì chưa được triển khai thành hệ thống end-to-end

- Tự tiếp nhận mọi yêu cầu bằng LLM và tự lập kế hoạch hoàn chỉnh.
- Tự khởi chạy/phối hợp 24 model agent độc lập.
- Tự sinh, chạy và xác minh code trong sandbox an toàn tích hợp.
- Tự tạo branch, commit, push và mở PR bằng một GitHub executor tích hợp trong runtime BotAI.
- Tự động hợp nhất conflict giữa các workspace.
- Provider miễn phí được xác minh tự động ở cấp tài khoản cho mọi nhà cung cấp.
- Quota ledger bền vững, liên tiến trình và theo ngày cho provider.
- Memory database phân tán, mã hoá mặc định hoặc đồng bộ đa thiết bị.
- Tự phát hành/deploy production.

Không nên xem các hạng mục trên là đã hoàn thành chỉ vì repository có class, schema, policy hoặc tài liệu mô tả hướng thiết kế.

---

## Bộ kỹ năng cho AI agent (SKILL.md)

Repository cung cấp bộ skill để AI agent có thể tiếp nhận nhiệm vụ và triển khai thay đổi theo đúng kiến trúc, quy trình kiểm thử và giới hạn an toàn của BotAI:

- [BotAI Implementation — skill điều phối chính](skills/botai-implementation/SKILL.md): vai trò, quy trình bắt đầu nhiệm vụ, kiến trúc, quy tắc triển khai, kiểm thử, PR và tiêu chí hoàn thành.
- [BotAI Architecture](skills/botai-architecture/SKILL.md): khảo sát kiến trúc và ranh giới trách nhiệm của các thành phần.
- [BotAI Development](skills/botai-development/SKILL.md): triển khai feature, bug fix, refactor, test và pull request.
- [BotAI Governance](skills/botai-governance/SKILL.md): bảo mật, ngân sách free-only, secrets, quyền hạn và phê duyệt.
- [BotAI Operations](skills/botai-operations/SKILL.md): cài đặt, vận hành, chẩn đoán và kiểm tra CI.
- [Architecture reference](skills/botai-implementation/references/architecture.md): bản đồ kiến trúc và ranh giới trách nhiệm của từng thành phần.
- [Implementation playbook](skills/botai-implementation/references/implementation-playbook.md): playbook triển khai bug fix, feature, refactor, kiểm thử, xử lý CI và báo cáo.
- [Guardrails reference](skills/botai-implementation/references/guardrails.md): quy tắc free-only, ngân sách, secrets, permissions và thao tác cần phê duyệt.

### Cách giao việc cho AI

1. Mở repository và cung cấp cho AI nội dung [BotAI Implementation Skill](skills/botai-implementation/SKILL.md).
2. Yêu cầu AI đọc các file reference liên quan trước khi sửa code.
3. Giao nhiệm vụ kèm kết quả mong muốn và tiêu chí chấp nhận.
4. Yêu cầu AI kiểm tra mã nguồn hiện tại, tạo feature branch, triển khai, bổ sung test và mở PR.
5. Chỉ chấp nhận kết quả khi CI xanh trên đúng commit mới nhất; việc merge/deploy vẫn cần phê duyệt riêng.

Skill này hướng dẫn AI triển khai dựa trên framework hiện có. Nó không tự biến BotAI thành một hệ thống agent tự trị hoàn chỉnh và không cấp thêm quyền truy cập, provider, quota hoặc quyền merge.

## 8. Tài liệu kỹ thuật liên quan

- [Kiến trúc](docs/ARCHITECTURE.md)
- [Luồng thực thi](docs/EXECUTION_FLOW.md)
- [Vận hành](docs/OPERATIONS.md)
- [Mô hình bảo mật](docs/SECURITY_MODEL.md)
- [Budget policy](docs/BUDGET_POLICY.md)
- [Provider adapter contract](docs/PROVIDER_ADAPTER.md)
- [Groq adapter](docs/GROQ_ADAPTER.md)
- [Đánh giá provider miễn phí](docs/FREE_PROVIDER_EVALUATION.md)
- [Task-agent result inspection](docs/RESULT_INSPECTION.md)
- [Đặc tả agent](docs/AGENT_SPECIFICATION.md)

---

## 9. Giấy phép

BotAI được phát hành theo giấy phép [MIT](LICENSE).


### Tự động tích hợp SKILL vào Project AI

Có thể dùng Auto Skill Installer để đưa bộ SKILL vào project của các coding agent phổ biến (Codex, Claude Code, Cursor, GitHub Copilot, Gemini CLI và OpenCode):

```bash
python scripts/install_skills.py --project /duong-dan/project-ai --platform all --dry-run
python scripts/install_skills.py --project /duong-dan/project-ai --platform all
```

Công cụ chỉ sao chép các gói SKILL đã kiểm tra; mặc định bỏ qua skill đích đã tồn tại, không ghi đè nội dung riêng, không chạy script được nhập và không cài vào thư mục cá nhân/toàn hệ thống. Xem [hướng dẫn Auto Skill Installer](docs/AUTO_SKILL_INSTALLER.md) trước khi sử dụng. ChatGPT web/mobile hoặc nền tảng hosted có thể yêu cầu import thủ công qua giao diện riêng; cài file vào project không tự kích hoạt skill ở cấp tài khoản.

- [BotAI Skill Installer](skills/botai-skill-installer/SKILL.md): hướng dẫn để AI tự kiểm tra, preview và cài bộ skill vào project đích.
