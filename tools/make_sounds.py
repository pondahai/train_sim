"""合成場景與行駛音效,寫到 sounds/。全部由程式產生,不含任何錄音。

用法: python tools/make_sounds.py
循環音效以頻譜合成,頭尾相接時不會有接縫。
"""
import os
import wave

import numpy as np

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sounds")
RATE = 22050


def noise(seconds, shape, seed):
    """週期為 seconds 的雜訊;shape(頻率陣列) 決定各頻率的強度。"""
    n = int(seconds * RATE)
    frequency = np.fft.rfftfreq(n, 1 / RATE)
    phase = np.random.default_rng(seed).uniform(0, 2 * np.pi, len(frequency))
    spectrum = shape(np.maximum(frequency, 1.0)) * np.exp(1j * phase)
    spectrum[0] = 0
    signal = np.fft.irfft(spectrum, n)
    return signal / signal.std()


def band(low, high, slope=2):
    return lambda f: 1 / np.sqrt((1 + (low / f) ** (2 * slope)) * (1 + (f / high) ** (2 * slope)))


def sway(seconds, seed, cycles=6):
    """緩慢起伏的週期包絡,平均約 1。"""
    t = np.arange(int(seconds * RATE)) / RATE / seconds
    rng = np.random.default_rng(seed)
    return 1 + sum(rng.uniform(.1, .3) * np.sin(2 * np.pi * (k * t + rng.random())) for k in range(1, cycles)) / 2


def add(target, start, signal):
    """把短聲音疊進循環音,超出結尾的部分接回開頭。"""
    index = (int(start * RATE) + np.arange(len(signal))) % len(target)
    np.add.at(target, index, signal)


def save(name, signal, peak):
    data = np.round(signal / np.abs(signal).max() * peak * 32767).astype("<i2")
    with wave.open(os.path.join(OUT, name), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(data.tobytes())
    print(f"{name}: {len(data) / RATE:.1f} 秒")


def rolling():
    signal = noise(4, band(40, 260), 1) + .35 * noise(4, band(500, 1600), 2) * sway(4, 3)
    return signal


def motor():
    # 變頻器的電磁音:220 Hz 與其諧波,播放時改變倍率唱出音階;1 秒整數頻率,任意倍率都能無縫循環
    t = np.arange(RATE) / RATE
    parts = ((1, 1), (2, .75), (3, .5), (4, .42), (5, .2), (6, .22), (8, .14), (10, .07))
    return sum(level * np.sin(2 * np.pi * 220 * n * t + n * n) for n, level in parts) * (1 + .12 * np.sin(2 * np.pi * 12 * t))


def brake():
    t = np.arange(2 * RATE) / RATE
    squeal = sum(level * np.sin(2 * np.pi * f * t + 2 * np.sin(2 * np.pi * 3 * t)) for f, level in ((1870, .5), (2410, .3), (3120, .15)))
    return noise(2, band(900, 4000), 4) * .8 + squeal * sway(2, 5)


def turnout():
    # 車輪壓過岔心:低沉的撞擊,加上鋼軌的短促金屬聲
    t = np.arange(int(.32 * RATE)) / RATE
    rng = np.random.default_rng(21)
    thump = 1.1 * np.sin(2 * np.pi * (62 * t + 3.2 * (1 - np.exp(-t * 28)))) * np.exp(-t * 17)
    ring = sum(level * np.sin(2 * np.pi * f * t + f) * np.exp(-t * decay)
               for f, level, decay in ((415, .34, 30), (930, .26, 42), (1710, .2, 60), (2860, .12, 85)))
    knock = .5 * rng.normal(size=len(t)) * np.exp(-t * 130)
    return (thump + ring + knock) * np.minimum(1, t / .001) * np.minimum(1, (t[-1] - t) / .03)


def platform():
    signal = .8 * noise(8, band(90, 300), 6) + .5 * noise(8, band(250, 900, 1.5), 7) * sway(8, 8, 14) ** 2
    rng = np.random.default_rng(9)
    for start in rng.uniform(0, 8, 26):  # 腳步聲
        t = np.arange(int(.09 * RATE)) / RATE
        add(signal, start, rng.uniform(.4, 1.1) * rng.normal(size=len(t)) * np.exp(-t * 60))
    return signal


def chime():
    signal = np.zeros(int(3.2 * RATE))
    for k, f in enumerate((587.33, 739.99, 880.0, 1174.66)):
        t = np.arange(int(1.6 * RATE)) / RATE
        tone = sum(level * np.sin(2 * np.pi * f * m * t) * np.exp(-t * decay) for m, level, decay in ((1, 1, 2.6), (2, .4, 4), (3, .15, 7)))
        add(signal, .32 * k, tone * np.minimum(1, t / .008))
    signal[-400:] *= np.linspace(1, 0, 400)
    return signal


def traffic():
    signal = noise(10, band(60, 380), 10) * .8
    for k in range(5):  # 車輛經過
        n = int(4 * RATE)
        add(signal, 2 * k + .7 * (k % 2), 1.2 * noise(4, band(150, 1100), 20 + k) * np.hanning(n) ** 3)
    return signal


def birds():
    signal = .05 * noise(10, band(2500, 5200), 11) * sway(10, 12)
    rng = np.random.default_rng(13)
    for start in np.sort(rng.uniform(0, 10, 9)):
        base = rng.uniform(2300, 4300)
        for k in range(rng.integers(2, 6)):
            t = np.arange(int(rng.uniform(.06, .13) * RATE)) / RATE
            sweep = base + rng.uniform(-900, 900) * t / t[-1]
            add(signal, start + k * .16, rng.uniform(.3, 1) * np.sin(2 * np.pi * np.cumsum(sweep) / RATE) * np.hanning(len(t)))
    return signal


def water():
    return noise(8, band(180, 700), 14) * sway(8, 15) ** 3 + .3 * noise(8, band(900, 3500), 16) * sway(8, 17, 12) ** 3


def tunnel():
    return noise(6, band(35, 170, 3), 18) * sway(6, 19) + .25 * noise(6, band(400, 900), 20)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name, make, peak in (("行駛_滾動.wav", rolling, .8), ("行駛_馬達.wav", motor, .7), ("行駛_煞車.wav", brake, .6), ("行駛_岔軌.wav", turnout, .9),
                             ("月台.wav", platform, .7), ("到站鈴.wav", chime, .7), ("車流.wav", traffic, .7),
                             ("鳥鳴.wav", birds, .6), ("河水.wav", water, .6), ("隧道.wav", tunnel, .8)):
        save(name, make(), peak)
