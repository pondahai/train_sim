# sound_system.py
"""桌面版與編輯器的聲音:場景音源(sound 指令)與列車行駛聲。

沒有音效裝置時全部變成無動作,不影響其他功能。
音量與左右聲道的算法、行駛聲的參數與 web/viewer.js 相同,修改時兩邊要一起改。
"""
import os

import numpy as np
import pygame

SOUND_DIR = "sounds"
VEHICLE_FILES = {"roll": "行駛_滾動.wav", "motor": "行駛_馬達.wav", "brake": "行駛_煞車.wav"}
# 仿西門子 GTO 變頻器的起步音階(半音,從 F3 起算),每升 VVVF_STEP m/s 換一個音,唱完後停在最後一音
VVVF_NOTES = (0, 2, 3, 5, 7, 8, 10, 12)
VVVF_STEP = 0.7
# 之後改成隨車速滑升,每換一次脈衝模式就降下來再升:(起始車速, 結束車速, 起始音, 結束音)
VVVF_MODES = ((9.0, 14.0, 10.0, 17.0), (14.0, 21.0, 8.0, 15.0), (21.0, 60.0, 7.0, 19.0))
VVVF_BASE = 174.61 / 220.0  # F3 對馬達音檔基頻的倍率
MOTOR_STEPS = 20  # pygame 不能即時變調,預先做好這麼多個半音
MAX_SOURCES = 12  # 同時播放的場景音源上限,取最大聲的


def source_gain(distance, radius, volume):
    return volume * max(0.0, 1.0 - distance / radius) ** 2


def motor_note(speed):
    """返回馬達聲的音高,單位為 F3 以上的半音數。"""
    for start, end, low, high in reversed(VVVF_MODES):
        if speed >= start:
            return low + (high - low) * min(1.0, (speed - start) / (end - start))
    return float(VVVF_NOTES[min(int(speed / VVVF_STEP), len(VVVF_NOTES) - 1)])


def vehicle_levels(speed, acceleration):
    """返回 (滾動音量, 馬達音量, 煞車音量)。speed 為 m/s 的絕對值。"""
    roll = 0.75 * min(1.0, speed / 25.0) ** 0.8
    effort = min(1.0, abs(acceleration) / 2.0)
    motor = min(1.0, speed / 0.15) * (0.03 + 0.4 * effort) * max(0.3, 1.0 - speed / 40.0)
    brake = 0.22 * min(1.0, max(0.0, -acceleration - 1.5)) * min(1.0, speed) * max(0.0, 1.0 - speed / 14.0)
    return roll, motor, brake


class SoundSystem:
    def __init__(self, vehicle=True, enabled=True):
        self.enabled = enabled
        self.available = False
        self._cache = {}
        self._sources = []
        self._playing = {}   # {音源編號: Channel}
        self._armed = set()  # 等待觸發的 once 音源
        self._vehicle = {}
        self._last_speed = 0.0
        self._acceleration = 0.0
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(44100, -16, 2, 1024)
            pygame.mixer.set_num_channels(40)
            self.available = True
        except pygame.error as e:
            print(f"警告: 無法使用音效裝置,將沒有聲音: {e}")
        if self.available and vehicle:
            self._prepare_vehicle()

    def load(self, filename):
        """返回 Sound;檔案不存在或無法讀取時返回 None(只警告一次)。"""
        if not self.available:
            return None
        if filename not in self._cache:
            sound = None
            try:
                sound = pygame.mixer.Sound(os.path.join(SOUND_DIR, filename))
            except (pygame.error, OSError) as e:
                print(f"警告: 無法讀取音效 '{filename}': {e}")
            self._cache[filename] = sound
        return self._cache[filename]

    def _prepare_vehicle(self):
        for key in ("roll", "brake"):
            sound = self.load(VEHICLE_FILES[key])
            if sound:
                self._vehicle[key] = [sound]
        motor = self.load(VEHICLE_FILES["motor"])
        if motor:
            wave = pygame.sndarray.array(motor)
            steps = []
            for ratio in VVVF_BASE * 2 ** (np.arange(MOTOR_STEPS) / 12):
                # 循環一圈的長度除以倍率,以週期內插重新取樣
                index = np.arange(int(round(len(wave) / ratio))) * (len(wave) / round(len(wave) / ratio))
                low = index.astype(int) % len(wave)
                part = (index % 1.0)[:, None]
                mixed = wave[low] * (1 - part) + wave[(low + 1) % len(wave)] * part
                steps.append(pygame.sndarray.make_sound(np.ascontiguousarray(mixed.astype(np.int16))))
            self._vehicle["motor"] = steps
        self._vehicle_channels = {}

    def set_scene(self, scene):
        self.stop_sources()
        self._sources = [data for _line_id, data in getattr(scene, "sounds", [])] if scene else []
        self._positions = np.array([data[1:4] for data in self._sources], dtype=float).reshape(-1, 3)
        self._armed = {i for i, data in enumerate(self._sources) if data[6] == "once"}

    def update(self, position, forward_xz, speed=None, dt=0.0):
        """每格呼叫。position、forward_xz 為聽者位置與水平朝向;speed 為車速,None 表示沒有列車。"""
        if not (self.available and self.enabled):
            return
        self._update_sources(np.asarray(position, dtype=float), forward_xz)
        if speed is not None and self._vehicle:
            self._update_vehicle(abs(speed), dt)

    def _update_sources(self, position, forward_xz):
        if not self._sources:
            return
        offsets = self._positions - position
        distances = np.sqrt((offsets ** 2).sum(axis=1))
        levels = {}
        for i in np.flatnonzero(distances < [data[4] for data in self._sources]):
            data = self._sources[i]
            levels[int(i)] = source_gain(distances[i], data[4], data[5])
        for i in [i for i, data in enumerate(self._sources) if data[6] == "once" and i not in levels]:
            self._armed.add(i)
        audible = sorted(levels, key=levels.get, reverse=True)[:MAX_SOURCES]
        for i in [i for i in self._playing if i not in audible]:
            channel = self._playing.pop(i)
            if self._sources[i][6] == "loop":
                channel.stop()
        length = max(1e-6, float(np.hypot(*forward_xz)))
        for i in audible:
            data = self._sources[i]
            channel = self._playing.get(i)
            if channel is None:
                if data[6] == "once" and i not in self._armed:
                    continue
                sound = self.load(data[7])
                channel = sound and pygame.mixer.find_channel()
                if not channel:
                    continue
                self._armed.discard(i)
                channel.play(sound, loops=-1 if data[6] == "loop" else 0)
                self._playing[i] = channel
            elif data[6] == "once" and not channel.get_busy():
                del self._playing[i]
                continue
            # 朝向的右側為 (-z, x)
            side = (-forward_xz[1] * offsets[i][0] + forward_xz[0] * offsets[i][2]) / length
            pan = 0.7 * side / max(distances[i], 5.0)
            channel.set_volume(levels[i] * min(1.0, 1.0 - pan), levels[i] * min(1.0, 1.0 + pan))

    def _update_vehicle(self, speed, dt):
        if dt > 0:
            measured = max(-4.0, min(4.0, (speed - self._last_speed) / dt))
            self._acceleration += (measured - self._acceleration) * min(1.0, dt * 6.0)
        self._last_speed = speed
        roll, motor, brake = vehicle_levels(speed, self._acceleration)
        levels = {("roll", 0): roll, ("brake", 0): brake}
        if "motor" in self._vehicle:
            levels[("motor", min(round(motor_note(speed)), MOTOR_STEPS - 1))] = motor
        for key in [key for key in self._vehicle_channels if levels.get(key, 0) < 0.002]:
            self._vehicle_channels.pop(key).fadeout(30)
        for (name, step), level in levels.items():
            if level < 0.002 or name not in self._vehicle:
                continue
            channel = self._vehicle_channels.get((name, step))
            if channel is None:
                channel = pygame.mixer.find_channel()
                if not channel:
                    continue
                channel.play(self._vehicle[name][step], loops=-1)
                self._vehicle_channels[(name, step)] = channel
            channel.set_volume(float(level))

    def stop_sources(self):
        for channel in self._playing.values():
            channel.stop()
        self._playing = {}

    def stop(self):
        self.stop_sources()
        for channel in getattr(self, "_vehicle_channels", {}).values():
            channel.stop()
        self._vehicle_channels = {}

    def set_enabled(self, enabled):
        self.enabled = enabled
        if not enabled:
            self.stop()

    def audition(self, filename, volume=1.0):
        """試聽單一檔案(最多 6 秒),返回是否成功。"""
        sound = self.load(filename)
        channel = sound and pygame.mixer.find_channel(True)
        if not channel:
            return False
        channel.play(sound, maxtime=6000)
        channel.set_volume(max(0.0, min(1.0, volume)))
        return True
