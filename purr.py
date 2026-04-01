"""
Soothing Purr - plays a synthesized cat purring sound when you hold Shift.

Hold Shift to purr. Close the window or press Escape to quit.

Dependencies: pip install numpy pygame
"""

import sys

import numpy as np
import pygame

SAMPLE_RATE = 44100
BUFFER_SIZE = 2048


def generate_purr_chunk(phase, frames):
    """Generate a chunk of purr audio starting at the given phase."""
    t = phase + np.arange(frames) / SAMPLE_RATE

    # Layer 1 — the original rumble tones
    tone = (
        0.35 * np.sin(2 * np.pi * 150 * t)
        + 0.25 * np.sin(2 * np.pi * 200 * t)
        + 0.15 * np.sin(2 * np.pi * 300 * t)
        + 0.10 * np.sin(2 * np.pi * 100 * t)
    )
    purr = 0.5 + 0.5 * np.sin(2 * np.pi * 25 * t)
    breath = 0.6 + 0.4 * np.sin(2 * np.pi * 2.5 * t)
    layer1 = tone * purr * breath

    # Layer 2 with wave amplitude
    tone2 = (
        0.35 * np.sin(2 * np.pi * 160 * t)
        + 0.25 * np.sin(2 * np.pi * 210 * t)
        + 0.15 * np.sin(2 * np.pi * 310 * t)
        + 0.10 * np.sin(2 * np.pi * 110 * t)
    )
    purr2 = 0.5 + 0.5 * np.sin(2 * np.pi * 23 * t)
    breath2 = 0.6 + 0.4 * np.sin(2 * np.pi * 2.0 * t)
    layer2_wave = 0.5 + 0.5 * np.sin(2 * np.pi * 0.1 * t)
    layer2 = tone2 * purr2 * breath2 * layer2_wave

    # Master volume wave
    master_wave = 0.3 + 0.7 * np.sin(2 * np.pi * 0.15 * t)

    samples = (2 * layer1 + 2 * layer2) * master_wave

    # Normalize
    peak = np.max(np.abs(samples))
    if peak > 0.95:
        samples = samples * (0.95 / peak)

    new_phase = phase + frames / SAMPLE_RATE
    return samples, new_phase


def make_silent_chunk(frames):
    return np.zeros(frames)


def samples_to_sound(samples):
    """Convert float samples to a pygame Sound object."""
    pcm = (samples * 32767).astype(np.int16)
    # Mono -> stereo for pygame
    stereo = np.column_stack((pcm, pcm))
    return pygame.sndarray.make_sound(stereo.copy())


pygame.init()
pygame.mixer.init(frequency=SAMPLE_RATE, size=-16, channels=2, buffer=BUFFER_SIZE)
screen = pygame.display.set_mode((400, 200))
pygame.display.set_caption("Soothing Purr")

font = pygame.font.SysFont(None, 36)
clock = pygame.time.Clock()

# Pre-generate a long purr buffer
CHUNK_SECONDS = 30
purr_samples, _ = generate_purr_chunk(0.0, SAMPLE_RATE * CHUNK_SECONDS)
purr_sound = samples_to_sound(purr_samples)

silent_samples = make_silent_chunk(SAMPLE_RATE)
silent_sound = samples_to_sound(silent_samples)

channel = pygame.mixer.Channel(0)
purring = False

print("=== Soothing Purr ===")
print("Hold Shift to purr. Press Escape or close window to quit.")

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            running = False

    keys = pygame.key.get_pressed()
    shift_held = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]

    if shift_held and not purring:
        channel.play(purr_sound, loops=-1)
        purring = True
    elif not shift_held and purring:
        channel.stop()
        purring = False

    screen.fill((30, 30, 40))
    if purring:
        text = font.render("Purring...", True, (180, 255, 180))
    else:
        text = font.render("Hold Shift to purr", True, (200, 200, 200))
    rect = text.get_rect(center=(200, 100))
    screen.blit(text, rect)
    pygame.display.flip()

    clock.tick(30)

pygame.quit()
print("Goodbye!")
