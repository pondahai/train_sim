# -*- coding: utf-8 -*-
"""場景命令列工具:不開編輯器也能查座標、檢查場景、截圖。

    python tools/scene_cli.py info                       # 路線摘要(各 start 的里程與終點)
    python tools/scene_cli.py track --from 5800 --to 7300 # 列出里程範圍內的軌道段
    python tools/scene_cli.py at 5839 7206               # 里程 → 世界座標/經緯度/行號
    python tools/scene_cli.py near 25.1206 121.5061      # 經緯度(或 --world x z)→ 最近里程與橫向距離
    python tools/scene_cli.py check                      # 檢查解析警告、缺少的貼圖、侵入軌道淨空的物件
    python tools/scene_cli.py shot out.png --at 5900     # 駕駛視角截圖
    python tools/scene_cli.py shot out.png --at 5900,30,20,-60,-20 --at 6100
    python tools/scene_cli.py shot out.png --eye 400 60 5600 --look 480 6 5700

--scene 可指定場景檔(預設 scene.txt)。shot 的 --at/--eye 可重複,多張會拼成一張圖。
--at 格式:里程[,側移[,高度[,yaw[,pitch]]]];側移與場景 rel_x 同向(正值=行進方向左側),
高度為相對軌面(預設 2.5,即駕駛視線),yaw 正值向左轉,pitch 正值向上。
"""
import argparse
import contextlib
import io
import math
import os
import sys
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import numpy as np

DRIVER_EYE_HEIGHT = 2.5
# 車輛淨空(相對軌道中心):半寬與取樣高度
CLEARANCE_HALF_WIDTH = 1.6
CLEARANCE_HEIGHTS = (0.35, 0.9, 1.01, 1.5, 2.0, 2.9, 3.8)  # 軌面以上的取樣高度;0.9 對應 0.8~1.0 的月台面
CLEARANCE_STEP = 2.0


def parse(scene_path, load_textures=False):
    """解析場景,返回 (scene, 解析過程的訊息)。"""
    import scene_parser
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        scene = scene_parser.parse_scene_file(scene_path, load_textures=load_textures)
    if scene is None:
        sys.exit(f"錯誤: 找不到場景檔 '{scene_path}'")
    return scene, log.getvalue()


def segments_with_distance(scene):
    distance = 0.0
    for segment in scene.track.segments:
        yield distance, segment
        distance += segment.length


def split_routes(scene):
    """依軌道是否相接切成數條路線,返回 [[(里程, 軌道段), ...], ...]。"""
    routes = []
    previous_end = None
    for distance, segment in segments_with_distance(scene):
        if previous_end is None or np.linalg.norm(segment.start_pos - previous_end) > 0.01:
            routes.append([])
        routes[-1].append((distance, segment))
        previous_end = np.array(segment.points[-1])
    return routes


def describe_position(scene, position):
    text = f"({position[0]:.1f}, {position[1]:.2f}, {position[2]:.1f})"
    latlon = scene.world_to_latlon(position[0], position[2])
    return text + (f"  緯經 {latlon[0]:.6f},{latlon[1]:.6f}" if latlon else "")


def heading(forward):
    return math.degrees(math.atan2(forward[1], forward[0]))


# --- 查詢 ---
def cmd_info(args):
    scene, _ = parse(args.scene)
    for index, route in enumerate(split_routes(scene), 1):
        first, last = route[0], route[-1]
        print(f"路線 {index}: 里程 {first[0]:.1f} ~ {last[0] + last[1].length:.1f}"
              f"(行 {first[1].source_line_number}~{last[1].source_line_number},{len(route)} 段)")
        print(f"  起點 {describe_position(scene, first[1].start_pos)}")
        print(f"  終點 {describe_position(scene, last[1].points[-1])}  朝向 {math.degrees(last[1].end_angle_rad):.2f}°")
    print("物件: " + ", ".join(f"{name} {len(getattr(scene, name))}" for name in
                             ("buildings", "cylinders", "trees", "spheres", "hills", "gableroofs", "flexroofs")))


def cmd_track(args):
    scene, _ = parse(args.scene)
    for distance, segment in segments_with_distance(scene):
        if distance + segment.length < args.start or distance > args.end:
            continue
        kind = type(segment).__name__.replace("Track", "")
        print(f"行 {segment.source_line_number:>5}  里程 {distance:8.1f}  {kind:<8} 長 {segment.length:6.1f}  "
              f"朝向 {math.degrees(segment.start_angle_rad):7.2f}°  {describe_position(scene, segment.start_pos)}")


def cmd_at(args):
    scene, _ = parse(args.scene)
    for distance in args.distance:
        position, forward = scene.track.get_position_orientation(distance)
        line = next((s.source_line_number for d, s in segments_with_distance(scene)
                     if distance <= d + s.length), "?")
        print(f"里程 {distance:.1f}  行 {line}  {describe_position(scene, position)}  朝向 {heading(forward):.2f}°")


def cmd_near(args):
    scene, _ = parse(args.scene)
    x, z = args.a, args.b
    if not args.world:
        world = scene.latlon_to_world(args.a, args.b)
        if world is None:
            sys.exit("錯誤: 場景沒有 latlon 錨點,請改用 --world")
        x, z = world
    for index, route in enumerate(split_routes(scene), 1):
        best = None
        for start, segment in route:
            for offset in np.linspace(0.0, segment.length, max(2, int(segment.length) + 1)):
                position, forward = segment.get_position_orientation(offset)
                dx, dz = x - position[0], z - position[2]
                gap = math.hypot(dx, dz)
                if best is None or gap < best[0]:
                    best = (gap, start + offset, dx * forward[1] - dz * forward[0])
        print(f"路線 {index}: 里程 {best[1]:.1f}  側移 {best[2]:+.1f}  距離 {best[0]:.1f}")


# --- 檢查 ---
def _bounds(world_vertices):
    return world_vertices[:, :3].min(axis=0), world_vertices[:, :3].max(axis=0)


def find_clearance_hits(scene):
    """找出侵入車輛淨空的建築與圓柱,返回 [(行號, 種類, 里程), ...]。"""
    import renderer
    samples = []
    for start, segment in segments_with_distance(scene):
        for offset in np.arange(0.0, segment.length, CLEARANCE_STEP):
            position, forward = segment.get_position_orientation(offset)
            for side in (-CLEARANCE_HALF_WIDTH, 0.0, CLEARANCE_HALF_WIDTH):
                for up in CLEARANCE_HEIGHTS:
                    samples.append((position[0] + side * forward[1], position[1] + up,
                                    position[2] - side * forward[0], start + offset))
    samples = np.asarray(samples)
    samples = samples[np.argsort(samples[:, 2])]  # 依 z 排序,每個物件只需比對自己 z 範圍內的取樣點
    points, distances = samples[:, :3], samples[:, 3]
    specs = [("building", scene.buildings, renderer.building_world_vertices,
              renderer.get_yxz_intrinsic_composite_rotation_4x4),
             ("cylinder", scene.cylinders, renderer.cylinder_world_vertices,
              renderer.get_yzx_intrinsic_composite_rotation_4x4)]
    hits = []
    for kind, entries, world_vertices, rotation_of in specs:
        for line_id, data in entries:
            low, high = _bounds(world_vertices(data))
            first, last = np.searchsorted(points[:, 2], (low[2], high[2]))
            near = first + np.flatnonzero(np.all((points[first:last] >= low) & (points[first:last] <= high), axis=1))
            if not len(near):
                continue
            local = (points[near] - data[1:4]) @ rotation_of(*data[4:7])[:3, :3]
            if kind == "building":
                w, d, h = data[7:10]
                inside = (abs(local[:, 0]) < w / 2) & (abs(local[:, 2]) < d / 2)
            else:
                h = data[8]
                inside = np.hypot(local[:, 0], local[:, 2]) < data[7]
            inside &= (local[:, 1] > 0) & (local[:, 1] < h)
            if inside.any():
                hits.append((line_id, kind, float(distances[near][inside].min())))
    return hits


def cmd_check(args):
    scene, log = parse(args.scene)
    problems = 0
    for line in log.splitlines():
        if line.startswith(("警告", "錯誤")):
            print(line)
            problems += 1

    used = {}
    for attr, index in (("buildings", 16), ("cylinders", 15), ("trees", 6), ("spheres", 15),
                        ("hills", 10), ("gableroofs", 15), ("flexroofs", 16)):
        for line_id, data in getattr(scene, attr):
            used.setdefault(data[index], []).append(line_id)
    for name, lines in sorted(used.items()):
        if not os.path.isfile(os.path.join(ROOT, "textures", name)):
            print(f"缺少貼圖: {name}(用了 {len(lines)} 次,首見於 {lines[0]})")
            problems += 1

    silent = {}
    for line_id, data in scene.sounds:
        silent.setdefault(data[7], []).append(line_id)
    for name, lines in sorted(silent.items()):
        if not os.path.isfile(os.path.join(ROOT, "sounds", name)):
            print(f"缺少音效: {name}(用了 {len(lines)} 次,首見於 {lines[0]})")
            problems += 1

    for line_id, kind, distance in find_clearance_hits(scene):
        print(f"侵入軌道淨空: {kind}(行 {line_id})於里程 {distance:.0f}")
        problems += 1
    print(f"檢查完成,{problems} 個問題。")
    return 1 if problems else 0


# --- 截圖 ---
def _parse_at(text):
    values = [float(v) for v in text.split(",")]
    defaults = [0.0, 0.0, DRIVER_EYE_HEIGHT, 0.0, 0.0]
    if len(values) > len(defaults):
        raise argparse.ArgumentTypeError("--at 最多 5 個數值")
    return values + defaults[len(values):]


def _camera_from_at(scene, at):
    distance, side, up, yaw, pitch = at
    position, forward = scene.track.get_position_orientation(distance)
    eye = np.array([position[0] + side * forward[1], position[1] + up, position[2] - side * forward[0]])
    # 世界朝向角增加時向 +Z(行進 +X 時的右側)轉,故向左為減
    angle = math.atan2(forward[1], forward[0]) - math.radians(yaw)
    pitch = math.radians(pitch)
    direction = np.array([math.cos(angle) * math.cos(pitch), math.sin(pitch), math.sin(angle) * math.cos(pitch)])
    return eye, direction, distance


def _camera_from_eye(eye, look):
    direction = np.asarray(look, float) - eye
    return np.asarray(eye, float), direction / np.linalg.norm(direction), 0.0


def cmd_shot(args):
    looks = args.look or []
    if len(looks) != len(args.eye or []):
        sys.exit("錯誤: 每個 --eye 都要有一個對應的 --look")
    if not args.at and not args.eye:
        sys.exit("錯誤: 需要 --at 或 --eye/--look")

    import pygame
    from OpenGL.GL import (glClear, glClearColor, glLoadIdentity, glMatrixMode, glReadPixels, glViewport,
                           glBindFramebuffer, glBindRenderbuffer, glFramebufferRenderbuffer, glGenFramebuffers,
                           glGenRenderbuffers, glRenderbufferStorage, glCheckFramebufferStatus,
                           GL_COLOR_ATTACHMENT0, GL_COLOR_BUFFER_BIT, GL_DEPTH_ATTACHMENT, GL_DEPTH_BUFFER_BIT,
                           GL_DEPTH_COMPONENT24, GL_FRAMEBUFFER, GL_FRAMEBUFFER_COMPLETE, GL_MODELVIEW,
                           GL_PROJECTION, GL_RENDERBUFFER, GL_RGB, GL_RGBA8, GL_UNSIGNED_BYTE)
    from OpenGL.GLU import gluLookAt, gluPerspective
    from PIL import Image

    width, height = args.size
    output = os.path.abspath(args.output)
    with contextlib.redirect_stdout(io.StringIO()):
        pygame.init()
        pygame.display.set_mode((64, 64), pygame.OPENGL | pygame.DOUBLEBUF | pygame.HIDDEN)
        import main
        import renderer
        import scene_parser
        import texture_loader
        scene_parser.set_texture_loader(texture_loader)
        renderer.init_renderer()
    scene, _ = parse(args.scene, load_textures=True)
    with contextlib.redirect_stdout(io.StringIO()):
        scene.track.create_all_segment_buffers()
        main.create_scene_buffers(scene)

    # 隱藏視窗的預設畫布內容不保證有效,改畫到自己的 framebuffer
    glBindFramebuffer(GL_FRAMEBUFFER, glGenFramebuffers(1))
    for storage, attachment in ((GL_RGBA8, GL_COLOR_ATTACHMENT0), (GL_DEPTH_COMPONENT24, GL_DEPTH_ATTACHMENT)):
        buffer = glGenRenderbuffers(1)
        glBindRenderbuffer(GL_RENDERBUFFER, buffer)
        glRenderbufferStorage(GL_RENDERBUFFER, storage, width, height)
        glFramebufferRenderbuffer(GL_FRAMEBUFFER, attachment, GL_RENDERBUFFER, buffer)
    if glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE:
        sys.exit("錯誤: 無法建立截圖用的 framebuffer")
    glViewport(0, 0, width, height)

    cameras = [_camera_from_at(scene, at) for at in args.at or []]
    cameras += [_camera_from_eye(eye, look) for eye, look in zip(args.eye or [], looks)]
    images = []
    for eye, direction, distance in cameras:
        background = scene.initial_background_info
        for trigger, info in scene.background_triggers:
            if distance >= trigger:
                background = info
        glClearColor(0.5, 0.7, 1.0, 1.0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(args.fov, width / height, 0.1, renderer.GROUND_SIZE * 4)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        gluLookAt(*eye, *(eye + direction), 0.0, 1.0, 0.0)
        view = SimpleNamespace(yaw=math.degrees(math.atan2(direction[0], direction[2])),
                               pitch=math.degrees(math.asin(direction[1])))
        if background:
            renderer.draw_background(background, view)
        renderer.draw_far_objects(scene, args.fov, width / height)
        renderer.draw_track(scene.track)
        renderer.draw_scene_objects(scene)
        pixels = glReadPixels(0, 0, width, height, GL_RGB, GL_UNSIGNED_BYTE)
        images.append(Image.frombytes("RGB", (width, height), pixels).transpose(Image.FLIP_TOP_BOTTOM))
    pygame.quit()

    columns = min(args.columns, len(images))
    rows = math.ceil(len(images) / columns)
    sheet = Image.new("RGB", (width * columns, height * rows))
    for i, image in enumerate(images):
        sheet.paste(image, (width * (i % columns), height * (i // columns)))
    sheet.save(output)
    print(f"已儲存 {output}({len(images)} 個視角)")


def main_cli():
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scene", default="scene.txt", help="場景檔(預設 scene.txt)")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("info", help="路線摘要").set_defaults(run=cmd_info)
    track = commands.add_parser("track", help="列出軌道段")
    track.add_argument("--from", dest="start", type=float, default=0.0)
    track.add_argument("--to", dest="end", type=float, default=math.inf)
    track.set_defaults(run=cmd_track)
    at = commands.add_parser("at", help="里程 → 座標")
    at.add_argument("distance", type=float, nargs="+")
    at.set_defaults(run=cmd_at)
    near = commands.add_parser("near", help="座標 → 最近里程")
    near.add_argument("a", type=float, help="緯度(或世界 X)")
    near.add_argument("b", type=float, help="經度(或世界 Z)")
    near.add_argument("--world", action="store_true", help="輸入為世界座標 x z")
    near.set_defaults(run=cmd_near)
    commands.add_parser("check", help="檢查場景").set_defaults(run=cmd_check)
    shot = commands.add_parser("shot", help="離屏截圖")
    shot.add_argument("output")
    shot.add_argument("--at", type=_parse_at, action="append", metavar="里程[,側移,高度,yaw,pitch]")
    shot.add_argument("--eye", type=float, nargs=3, action="append", metavar=("X", "Y", "Z"))
    shot.add_argument("--look", type=float, nargs=3, action="append", metavar=("X", "Y", "Z"))
    shot.add_argument("--size", type=int, nargs=2, default=(960, 540), metavar=("W", "H"))
    shot.add_argument("--fov", type=float, default=45.0)
    shot.add_argument("--columns", type=int, default=2, help="拼圖欄數(預設 2)")
    shot.set_defaults(run=cmd_shot)

    args = parser.parse_args()
    if hasattr(args, "output"):
        args.output = os.path.abspath(args.output)
    args.scene = os.path.abspath(args.scene)
    os.chdir(ROOT)  # 貼圖路徑相對於專案根目錄
    return args.run(args) or 0


if __name__ == "__main__":
    sys.exit(main_cli())
