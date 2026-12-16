"""Controlled receive-only acquisition. The only public device result is an aggregate."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from threading import Condition, Thread

import numpy as np

from .dsp import Spectrum, db
from .recording import number


@dataclass(frozen=True)
class Block:
    generation: int
    start: int
    samples: np.ndarray


class SampleQueue:
    """Single producer, single consumer. Drop newest, advance the input clock anyway."""

    def __init__(self, capacity=8):
        if type(capacity) is not int or not 1 <= capacity <= 1024:
            raise ValueError("queue size must be 1..1024")
        self.capacity = capacity
        self.buffer = deque()
        self.cv = Condition()
        self.generation = 0
        self.closed = True
        self.restart()

    def restart(self):
        with self.cv:
            if not self.closed or self.buffer:
                raise RuntimeError("close and drain before restart")
            self.generation += 1
            self.arrived = self.dropped_samples = self.dropped_blocks = self.high_water = 0
            self.closed = False

    def push(self, data):
        data = np.asarray(data)
        if data.ndim != 1 or not len(data) or len(data) > 65536 or not np.iscomplexobj(data):
            raise ValueError("expected 1..65536 I/Q samples")
        with self.cv:
            if self.closed:
                raise RuntimeError("queue closed")
            start = self.arrived
            self.arrived += len(data)
            if len(self.buffer) >= self.capacity:
                self.dropped_samples += len(data)
                self.dropped_blocks += 1
                return False
            self.buffer.append(Block(self.generation, start, data.copy()))
            self.high_water = max(self.high_water, len(self.buffer))
            self.cv.notify()
            return True

    def close(self):
        with self.cv:
            self.closed = True
            self.cv.notify_all()

    def take(self):
        with self.cv:
            self.cv.wait_for(lambda: self.buffer or self.closed)
            return self.buffer.popleft() if self.buffer else None

    def stats(self):
        with self.cv:
            return {
                k: getattr(self, k)
                for k in (
                    "arrived",
                    "dropped_blocks",
                    "dropped_samples",
                    "generation",
                    "high_water",
                )
            }


def monitor(
    *, authorized=False, center_hz, rate_hz, blocks=64, size=16384, capacity=8, factory=None
):
    """Inspect controlled RX in memory, returning only aggregate load and quality counts."""
    if authorized is not True:
        raise PermissionError("device access requires an authorized controlled experiment")
    if not (
        number(rate_hz) > 0
        and number(center_hz) > 0
        and type(blocks) is int
        and 1 <= blocks <= 100000
        and type(size) is int
        and 512 <= size <= 65536
        and size % 512 == 0
    ):
        raise ValueError("invalid tuning, rate, block count or size")
    queue = SampleQueue(capacity)
    if factory is None:
        from rtlsdr import RtlSdr

        factory = RtlSdr
    errors = []

    def receive():
        device = None
        try:
            device = factory()
            device.sample_rate = rate_hz
            device.center_freq = center_hz
            for _ in range(blocks):
                chunk = device.read_samples(size)
                if len(chunk) != size:
                    raise OSError("short device read")
                queue.push(chunk)
        except Exception as e:
            errors.append(e)
        finally:
            try:
                if device is not None:
                    device.close()
            except Exception as e:
                errors.append(e)
            finally:
                queue.close()

    thread = Thread(target=receive, daemon=True)
    thread.start()
    valid = busy = clipped = invalid = 0
    sum_power = 0.0
    while (block := queue.take()) is not None:
        x = block.samples
        if not np.isfinite(x).all():
            invalid += 1
            continue
        frame = Spectrum(x, rate_hz)
        if frame.clip:
            clipped += 1
            continue
        p = frame.power
        p[size // 2 - 2 : size // 2 + 3] = 0
        valid += 1
        busy += int(p.max() > frame.threshold)
        sum_power += float(np.mean(np.abs(x) ** 2))
    thread.join()
    if errors:
        raise OSError(f"receiver stopped after {queue.stats()}: {errors[0]}") from errors[0]
    return dict(
        queue.stats(),
        valid_blocks=valid,
        clipped_blocks=clipped,
        invalid_blocks=invalid,
        occupied_blocks=busy,
        occupied_fraction=busy / valid if valid else None,
        mean_level_dbfs=db(sum_power / valid) if valid else None,
        hardware_loss="unknown",
        calibrated=False,
    )
