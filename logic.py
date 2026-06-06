from dataclasses import dataclass
from typing import Dict, List, Optional

@dataclass
class Block:
    name: str
    value: str
    state: str = "I"
    last_used: int = 0

    def copy(self) -> "Block":
        return Block(self.name, self.value, self.state, self.last_used)


class Cache:
    def __init__(self, processor_id: int, maxsize: int = 4):
        self.processor_id = processor_id
        self.maxsize = maxsize
        self.lines: List[Block] = []
        self.usage_counter = 0

    def touch(self, block: Block) -> None:
        self.usage_counter += 1
        block.last_used = self.usage_counter

    def find(self, name: str) -> Optional[Block]:
        for block in self.lines:
            if block.name == name:
                return block
        return None

    def has_copy(self, name: str) -> bool:
        block = self.find(name)
        return block is not None and block.state != "I"

    def load_block(self, block: Block, writeback_callback=None) -> Block:
        existing = self.find(block.name)
        if existing:
            existing.value = block.value
            existing.state = block.state
            self.touch(existing)
            return existing

        if len(self.lines) >= self.maxsize:
            self.evict_if_needed(writeback_callback)

        new_block = block.copy()
        self.touch(new_block)
        self.lines.append(new_block)
        return new_block

    def evict_if_needed(self, writeback_callback=None) -> None:
        while len(self.lines) >= self.maxsize:
            oldest = min(self.lines, key=lambda b: b.last_used)
            self.lines.remove(oldest)
            if oldest.state == "M" and writeback_callback is not None:
                writeback_callback(oldest)

    def invalidate(self, name: str, writeback_callback=None) -> bool:
        block = self.find(name)
        if block and block.state != "I":
            if block.state == "M" and writeback_callback is not None:
                writeback_callback(block)
            block.state = "I"
            return True
        return False

    def snapshot(self) -> List[Dict[str, str]]:
        return [
            {"Block": block.name, "Value": block.value, "State": block.state}
            for block in sorted(self.lines, key=lambda b: b.last_used, reverse=True)
            if block.state != "I"
        ]


class SharedMemory:
    def __init__(self):
        self.blocks: Dict[str, str] = {
            "A": "10",
            "B": "20",
            "C": "30",
            "D": "40",
            "E": "50",
            "F": "60",
            "G": "70",
            "H": "80",
        }

    def read(self, name: str) -> str:
        return self.blocks.get(name, "0")

    def write(self, name: str, value: str) -> None:
        self.blocks[name] = value

    def snapshot(self) -> List[Dict[str, str]]:
        return [{"Block": name, "Value": value} for name, value in sorted(self.blocks.items())]


class MESISimulator:
    def __init__(self):
        self.memory = SharedMemory()
        self.caches: List[Cache] = [Cache(i + 1) for i in range(4)]

    def writeback_to_memory(self, block: Block) -> None:
        self.memory.write(block.name, block.value)

    def invalidate_other_copies(self, name: str, exclude_processor: int) -> None:
        for cache in self.caches:
            if cache.processor_id != exclude_processor:
                cache.invalidate(name, writeback_callback=self.writeback_to_memory)

    def collect_shared_owners(self, name: str, exclude_processor: int) -> List[Block]:
        owners: List[Block] = []
        for cache in self.caches:
            if cache.processor_id == exclude_processor:
                continue
            block = cache.find(name)
            if block and block.state != "I":
                owners.append(block)
        return owners

    def process_request(self, processor_id: int, operation: str, block_name: str, value: Optional[str] = None) -> Dict[str, str]:
        cache = self.caches[processor_id - 1]
        if operation.lower() == "read":
            return self.read(processor_id, block_name)
        if operation.lower() == "write":
            return self.write(processor_id, block_name, value or "")
        return {"status": "Error", "detail": "Unknown operation"}

    def read(self, processor_id: int, block_name: str) -> Dict[str, str]:
        cache = self.caches[processor_id - 1]
        block = cache.find(block_name)

        if block and block.state != "I":
            return {
                "status": "Hit",
                "detail": f"P{processor_id} read hit for block {block_name} (state={block.state}).",
            }

        shared_owners = self.collect_shared_owners(block_name, exclude_processor=processor_id)
        if shared_owners:
            value = shared_owners[0].value
            for owner in shared_owners:
                if owner.state == "M":
                    self.writeback_to_memory(owner)
                owner.state = "S"
            new_state = "S"
            loaded_block = cache.load_block(Block(block_name, value, state=new_state), writeback_callback=self.writeback_to_memory)
            return {
                "status": "Miss",
                "detail": f"P{processor_id} read miss for {block_name}. Loaded from cache snoop, shared state S.",
            }

        value = self.memory.read(block_name)
        loaded_block = cache.load_block(Block(block_name, value, state="E"), writeback_callback=self.writeback_to_memory)
        return {
            "status": "Miss",
            "detail": f"P{processor_id} read miss for {block_name}. Loaded from GSM memory in state E.",
        }

    def write(self, processor_id: int, block_name: str, value: str) -> Dict[str, str]:
        cache = self.caches[processor_id - 1]
        block = cache.find(block_name)

        if block and block.state == "M":
            block.value = value
            return {
                "status": "Hit",
                "detail": f"P{processor_id} write hit for {block_name}. Updated in M state.",
            }

        if block and block.state in {"E", "S"}:
            self.invalidate_other_copies(block_name, exclude_processor=processor_id)
            block.state = "M"
            block.value = value
            return {
                "status": "Hit",
                "detail": f"P{processor_id} write hit for {block_name}. Upgraded to M and invalidated other copies.",
            }

        shared_owners = self.collect_shared_owners(block_name, exclude_processor=processor_id)
        if shared_owners:
            for owner in shared_owners:
                if owner.state == "M":
                    self.writeback_to_memory(owner)
                owner.state = "I"
            self.invalidate_other_copies(block_name, exclude_processor=processor_id)
            cache.load_block(Block(block_name, value, state="M"), writeback_callback=self.writeback_to_memory)
            return {
                "status": "Miss",
                "detail": f"P{processor_id} write miss for {block_name}. Invalidated copies and loaded M state.",
            }

        mem_value = self.memory.read(block_name)
        cache.load_block(Block(block_name, value, state="M"), writeback_callback=self.writeback_to_memory)
        return {
            "status": "Miss",
            "detail": f"P{processor_id} write miss for {block_name}. Loaded from GSM memory and granted ownership M.",
        }

    def get_cache_snapshots(self) -> List[List[Dict[str, str]]]:
        return [cache.snapshot() for cache in self.caches]

    def get_memory_snapshot(self) -> List[Dict[str, str]]:
        return self.memory.snapshot()
