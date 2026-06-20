"""追踪构建器 - 记录每一步的操作细节"""

from app.schemas import TraceStep


class TraceBuilder:
    def __init__(self):
        self.steps: list[TraceStep] = []

    def add(self, step: str, detail: str, count: int = 0):
        self.steps.append(TraceStep(step=step, detail=detail, count=count))

    def to_list(self) -> list[TraceStep]:
        return self.steps
