# memory.py
from typing import List, Dict

class WorkingMemory:
    def __init__(self, capacity: int = 6):
        self.capacity = capacity
        self.buffer: List[Dict[str, str]] = []

    def add(self, role: str, content: str):
        self.buffer.append({"role": role, "content": content})
        if len(self.buffer) > self.capacity:
            self.buffer.pop(0)

    def as_chat(self) -> List[Dict[str, str]]:
        return self.buffer
