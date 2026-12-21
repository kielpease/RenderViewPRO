"""Bounded frame selection, independent of Blender and UI state."""

import re

MAX_FRAMES = 10000
MIN_FRAME = -1048574
MAX_FRAME = 1048574


def parse_frames(expression: str) -> tuple[int, ...]:
    """Expand comma-separated frames/inclusive ranges, sorted without duplicates."""
    if not expression.strip() or len(expression) > 4096:
        raise ValueError('Enter frames such as 1-4,5,8 (maximum 4096 characters)')
    frames = set()
    for token in expression.split(','):
        match = re.fullmatch(r'\s*(-?\d+)\s*(?:-\s*(-?\d+))?\s*', token)
        if not match:
            raise ValueError(f'Invalid frame selection: {token.strip()!r}; use 1-4,5,8')
        start = int(match[1])
        end = int(match[2]) if match[2] is not None else start
        if not MIN_FRAME <= start <= end <= MAX_FRAME:
            raise ValueError('Frame ranges must ascend and stay within Blender frame limits')
        if end - start + 1 > MAX_FRAMES:
            raise ValueError(f'Select at most {MAX_FRAMES} frames per job')
        frames.update(range(start, end + 1))
        if len(frames) > MAX_FRAMES:
            raise ValueError(f'Select at most {MAX_FRAMES} frames per job')
    return tuple(sorted(frames))


def selected_frames(mode: str, current: int, start: int, end: int,
                    step: int, expression: str) -> tuple[int, ...]:
    """Resolve Single, Custom or the scene's full playback range."""
    if mode == 'SINGLE':
        return (current,)
    if mode == 'CUSTOM':
        return parse_frames(expression)
    if mode != 'ALL' or step < 1 or end < start:
        raise ValueError('Invalid render frame mode or scene range')
    frames = range(start, end + 1, step)
    if len(frames) > MAX_FRAMES:
        raise ValueError(f'Select at most {MAX_FRAMES} frames per job')
    return tuple(frames)
