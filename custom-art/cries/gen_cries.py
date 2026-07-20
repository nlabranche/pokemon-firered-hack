"""Synthesize custom Pokémon cries for Demon, Lucky and Fidgy.

Output: mono 8-bit unsigned WAV at 10512 Hz (FireRed cry format).
  demon.wav  - ghost-husky: deep bark + eerie descending howl tail
  lucky.wav  - happy dog: bright double bark
  fidgy.wav  - parrot: raspy squawk + rising chirp
"""
import math, os, random, struct, wave

SR = 10512
OUT = os.path.dirname(os.path.abspath(__file__))
random.seed(45)  # deterministic builds (45 = Demon's level on the card)


def synth(dur, fn):
    """Render fn(t, i) -> [-1, 1] into a sample list."""
    n = int(dur * SR)
    return [fn(i / SR, i) for i in range(n)]


def saw(ph):
    return 2.0 * (ph % 1.0) - 1.0


def sq(ph):
    return 1.0 if (ph % 1.0) < 0.5 else -1.0


class Noise:
    """Low-passed noise (one-pole)."""
    def __init__(self, a):
        self.a, self.y = a, 0.0
    def __call__(self):
        self.y += self.a * (random.uniform(-1, 1) - self.y)
        return self.y


def bark(dur, f0, f1, grit=0.55, punch=28.0):
    """One dog bark: pitch drops f0->f1, noisy attack, exponential decay."""
    ph = [0.0]
    nz = Noise(0.35)
    def gen(t, i):
        prog = t / dur
        f = f0 + (f1 - f0) * prog
        ph[0] += f / SR
        env = math.exp(-punch * t) * (1 - math.exp(-900 * t))
        tone = 0.7 * saw(ph[0]) + 0.3 * sq(ph[0] * 0.5)
        return env * ((1 - grit) * tone + grit * nz() * 2.2)
    return synth(dur, gen)


def silence(dur):
    return [0.0] * int(dur * SR)


def howl_tail(dur, f0, f1):
    """Eerie descending tone with deepening vibrato and a detuned ghost voice."""
    def gen(t, i):
        prog = t / dur
        vib = math.sin(2 * math.pi * 6.0 * t) * (4 + 26 * prog)
        f = f0 * (f1 / f0) ** prog + vib
        env = math.exp(-2.6 * t) * min(1.0, t / 0.03) * (1 - prog * 0.4)
        a = math.sin(2 * math.pi * f * t)
        b = math.sin(2 * math.pi * f * 1.011 * t + 0.7)   # detuned ghost
        trem = 1 - 0.35 * (0.5 + 0.5 * math.sin(2 * math.pi * 9 * t))
        return env * trem * (0.62 * a + 0.38 * b)
    return synth(dur, gen)


def squawk(dur, f0, f1):
    """Harsh parrot squawk: swept saw, strong amplitude rasp, hard clip."""
    ph = [0.0]
    nz = Noise(0.5)
    def gen(t, i):
        prog = t / dur
        f = f0 + (f1 - f0) * prog
        ph[0] += f / SR
        rasp = 0.55 + 0.45 * sq(t * 27.0)
        env = min(1.0, t / 0.015) * (1 - prog ** 2)
        s = (0.85 * saw(ph[0]) + 0.25 * nz()) * rasp * env * 2.0
        return max(-0.85, min(0.85, s))                    # hard clip = harshness
    return synth(dur, gen)


def chirp(dur, f0, f1):
    """Clean rising whistle."""
    def gen(t, i):
        prog = t / dur
        f = f0 * (f1 / f0) ** prog
        env = math.sin(math.pi * min(1.0, prog)) ** 0.7
        return env * math.sin(2 * math.pi * f * t * (1 + 0.004 * math.sin(60 * t)))
    return synth(dur, gen)


def soft_clip(x):
    return math.tanh(1.4 * x)


def write_wav(name, samples):
    peak = max(abs(s) for s in samples) or 1.0
    data = bytes(max(0, min(255, int(128 + soft_clip(s / peak * 0.92) * 127))) for s in samples)
    w = wave.open(os.path.join(OUT, name), "wb")
    w.setnchannels(1)
    w.setsampwidth(1)
    w.setframerate(SR)
    w.writeframes(data)
    w.close()
    print(name, len(samples), "samples,", round(len(samples) / SR, 2), "s")


# ---- DEMON: one deep bark, then a ghostly falling howl ----
demon = bark(0.20, 230, 100, grit=0.5, punch=20) + howl_tail(0.55, 520, 140)
write_wav("demon.wav", demon)

# ---- LUCKY: two bright happy barks, second slightly higher ----
lucky = (bark(0.16, 330, 180, grit=0.6, punch=26) + silence(0.07)
         + bark(0.18, 380, 210, grit=0.55, punch=24))
write_wav("lucky.wav", lucky)

# ---- FIDGY: raspy squawk then a cheeky rising chirp ----
fidgy = squawk(0.30, 980, 640) + silence(0.03) + chirp(0.30, 750, 1500)
write_wav("fidgy.wav", fidgy)

print("DONE ->", OUT)
