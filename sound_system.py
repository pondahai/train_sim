# sound_system.py
"""桌面版與編輯器的聲音:場景音源(sound 指令)與列車行駛聲。

沒有音效裝置時全部變成無動作,不影響其他功能。
音量與左右聲道的算法、行駛聲的參數與 web/viewer.js 相同,修改時兩邊要一起改。
"""
import os

import numpy as np
import pygame

SOUND_DIR = "sounds"
# 列車聲音的預設值;場景檔的 vehiclesound、vvvfnotes、vvvfmodes 指令可以改掉。車速單位為 m/s,音高為 F3 以上的半音數
DEFAULT_VEHICLE_SOUND = {
    "files": {"roll": ("行駛_滾動.wav", 1.0), "motor": ("行駛_馬達.wav", 1.0), "brake": ("行駛_煞車.wav", 1.0)},  # (檔名, 音量)
    "motor_hz": 220.0,  # 馬達音檔本身的音高
    # 仿西門子 GTO 變頻器的起步音階,每升 step 換一個音,唱完後停在最後一音
    "notes": (0, 2, 3, 5, 7, 8, 10, 12),
    "step": 0.7,
    # 之後改成隨車速滑升,每換一次脈衝模式就降下來再升:(起始車速, 結束車速, 起始音, 結束音)
    "modes": ((9.0, 14.0, 10.0, 17.0), (14.0, 21.0, 8.0, 15.0), (21.0, 60.0, 7.0, 19.0)),
}
VVVF_ROOT = 174.61  # F3
NOTE_RANGE = (-24, 36)  # 指令可用的音高範圍
# 各車軸到駕駛位置的距離(公尺)與音量倍率;沒有 vehicle 指令時使用:第一節車前後轉向架,以及第二節車的前轉向架
AXLES = ((2.0, 1.0), (4.1, 0.9), (16.5, 0.55), (18.6, 0.5), (25.5, 0.3), (27.6, 0.27))
VEHICLE_FRONT = 0.95  # 車頭端在列車里程前方幾公尺,與 web/viewer.js 相同
MAX_STEP = 20.0  # 一格內移動超過這個距離視為跳站,不播岔軌聲
MAX_SOURCES = 12  # 同時播放的場景音源上限,取最大聲的


def source_gain(distance, radius, volume):
    return volume * max(0.0, 1.0 - distance / radius) ** 2


def motor_note(speed, settings=DEFAULT_VEHICLE_SOUND):
    """返回馬達聲的音高,單位為 F3 以上的半音數。"""
    for start, end, low, high in sorted(settings["modes"], reverse=True):
        if speed >= start:
            return low + (high - low) * min(1.0, (speed - start) / (end - start))
    notes = settings["notes"]
    return float(notes[min(int(speed / settings["step"]), len(notes) - 1)])


def vehicle_axles(vehicle):
    """由 vehicle 指令的尺寸算出各車軸的 (到駕駛位置的距離, 音量倍率),越後面越小聲。"""
    if vehicle is None:
        return AXLES
    middle, half, wheel = vehicle["length"] / 2, vehicle["spacing"] / 2, vehicle["wheelbase"] / 2
    offsets = sorted({bogie + axle - VEHICLE_FRONT for bogie in (middle - half, middle + half) for axle in (-wheel, wheel)})
    return tuple((offset, min(1.0, max(0.2, 1.0 - 0.0275 * (offset - 2.0)))) for offset in offsets)


def joint_hits(joints, before, after, speed, axles=AXLES):
    """返回這一格內各車軸壓過岔軌接縫的 [(音量, 音效檔名), ...]。joints 為 Track.find_turnout_joints() 的結果。"""
    if before is None or before == after or abs(after - before) > MAX_STEP:
        return []
    low, high = sorted((before, after))
    strength = 0.55 + 0.45 * min(1.0, abs(speed) / 20.0)
    return [(level * axle_level * strength, sound) for offset, axle_level in axles
            for station, level, sound in joints if low < station + offset <= high]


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
        self._vehicle_channels = {}
        self._vehicle_enabled = vehicle
        self._vehicle_settings = None
        self._joints = []
        self._axles = AXLES
        self._last_distance = None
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
            self._prepare_vehicle(DEFAULT_VEHICLE_SOUND)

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

    def _prepare_vehicle(self, settings):
        if settings == self._vehicle_settings:
            return
        self._stop_vehicle()
        self._vehicle, self._vehicle_settings = {}, settings
        files = settings["files"]
        for key in ("roll", "brake"):
            sound = self.load(files[key][0])
            if sound:
                self._vehicle[key] = {0: sound}
        motor = self.load(files["motor"][0])
        if motor:
            wave = pygame.sndarray.array(motor)
            pitches = [*settings["notes"], *(note for mode in settings["modes"] for note in mode[2:])]
            steps = {}  # pygame 不能即時變調,預先做好用得到的每個半音
            for step in range(round(min(pitches)), round(max(pitches)) + 1):
                ratio = VVVF_ROOT / settings["motor_hz"] * 2 ** (step / 12)
                # 循環一圈的長度除以倍率,以週期內插重新取樣
                index = np.arange(int(round(len(wave) / ratio))) * (len(wave) / round(len(wave) / ratio))
                low = index.astype(int) % len(wave)
                part = (index % 1.0)[:, None]
                mixed = wave[low] * (1 - part) + wave[(low + 1) % len(wave)] * part
                steps[step] = pygame.sndarray.make_sound(np.ascontiguousarray(mixed.astype(np.int16)))
            self._vehicle["motor"] = steps

    def set_scene(self, scene):
        self.stop_sources()
        self._sources = [data for _line_id, data in getattr(scene, "sounds", [])] if scene else []
        self._positions = np.array([data[1:4] for data in self._sources], dtype=float).reshape(-1, 3)
        if self.available and self._vehicle_enabled and scene:
            self._prepare_vehicle(scene.vehicle_sound)
        self._axles = vehicle_axles(scene.vehicle) if scene else AXLES
        self._joints = scene.track.find_turnout_joints() if scene and self._vehicle_enabled else []
        self._last_distance = None
        self._armed = {i for i, data in enumerate(self._sources) if data[6] == "once"}

    def update(self, position, forward_xz, speed=None, dt=0.0, distance=None):
        """每格呼叫。position、forward_xz 為聽者位置與水平朝向;speed 為車速,None 表示沒有列車;distance 為里程。"""
        if not (self.available and self.enabled):
            return
        self._update_sources(np.asarray(position, dtype=float), forward_xz)
        if speed is not None and self._vehicle:
            self._update_vehicle(abs(speed), dt)
            self._play_joints(distance, speed)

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
            levels[("motor", round(motor_note(speed, self._vehicle_settings)))] = motor
        levels = {key: level * self._vehicle_settings["files"][key[0]][1] for key, level in levels.items()}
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

    def _play_joints(self, distance, speed):
        before, self._last_distance = self._last_distance, distance
        if distance is None:
            return
        for level, filename in joint_hits(self._joints, before, distance, speed, self._axles):
            sound = self.load(filename)
            channel = sound and pygame.mixer.find_channel()
            if channel:
                channel.play(sound)
                channel.set_volume(level)

    def stop_sources(self):
        for channel in self._playing.values():
            channel.stop()
        self._playing = {}

    def stop(self):
        self.stop_sources()
        self._stop_vehicle()

    def _stop_vehicle(self):
        for channel in self._vehicle_channels.values():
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
