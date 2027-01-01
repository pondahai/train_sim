// 網頁檢視器:讀取 web_export.py 輸出的場景資料,用 Three.js 顯示並模擬行駛。
// 光影刻意在 sRGB 數值上直接計算,以接近桌面版(renderer.py)的畫面。

const EYE = { up: 2.7, forward: -0.5, left: 1.0 };          // 與 camera.py 相同
const TRAM = { max: 60, accelerate: 2, brake: 3, friction: 0.2 }; // m/s、m/s²,與 tram.py 相同
const LIGHT_POSITION = [100, 150, 100];
const AMBIENT = 0.4;
// 各類物件的環境光倍率:桌面版每種著色器的環境光不同,場景只有一個環境光,因此在材質上調整
const AMBIENT_SCALE = { trees: 4, hills: 0.4, gableroofs: 2.2, flexroofs: 2.2, track: 2.2 };
const NEAR = 0.1, FAR = 800;
// 光影效果(陰影與霧);關閉時的光線與桌面版相同
const FOG = { near: 200, far: FAR };
const SUNLIGHT = { ambient: 0.52, direct: 0.68 }; // 環境光比桌面版高,背光面與陰影裡才看得清楚;總和相同
// skydome 有寫太陽位置時,陽光依仰角變暖變暗;仰角 35 度以上與白天相同
const DUSK = { below: 35, full: 5, lowest: 13, ambient: [0.78, 0.70, 0.80], direct: [1.16, 0.74, 0.42] }; // lowest:光線的最低仰角,再低影子會長到看不出形狀
const SHADOW = {
  mapSize: 2048,
  radius: 170,        // 陰影涵蓋電車周圍的半徑
  fade: [105, 142],   // 在這段距離內逐漸淡出,必須小於 radius - step
  step: 25,           // 電車離上次更新的位置超過這個距離才重畫陰影貼圖(場景是靜態的,不必每幀畫)
  distance: 600,      // 光源離中心的距離,要高過場景中的物件
  strength: 0.75,
};
const RAIL_WIDTH = 0.08, RAIL_HEIGHT = 0.15; // 軌頭寬、軌條高(公尺)
const RAIL_RUST = [0.36, 0.24, 0.18];     // 軌腰的鏽色
const STATION_RANGE = 90; // 離月台中央多近時顯示站名
const BAKE_SPAN = 3;      // 小地圖烘焙範圍是顯示範圍的幾倍
const BAKE_BUDGET = 30;   // 停車時每格最多花幾毫秒畫小地圖;行駛中每格只畫一小步
const BAKE_EARLY = 0.5;   // 離烘焙中心超過可移動範圍的這個比例時,開始準備下一張
const MAP_TILE = 512, MAP_OVERLAP = 16; // 小地圖底圖每塊的像素與重疊
const ROUTE_CHUNK = 200;  // 小地圖路線每段的點數
const FOOTPRINT_BLOCK = 250; // 小地圖輪廓分塊的邊長(公尺)
const LOCKED_SENSITIVITY = 0.1 * Math.PI / 180; // 滑鼠鎖定時每像素轉動的角度,與 camera.py 相同
const ZOOMS = [1, 3, 8]; // 望遠的倍率,按 Z 依序切換
// 分區載入:依行車方向由近到遠下載,還沒載好的路段不讓車開進去
const ZONES = {
  margin: 5,     // 前方沒載好時,停在邊界前幾公尺
  spacing: 100,  // 沿軌道每隔幾公尺判斷看得到哪些分區
  opening: 1200, // 開場時載好前方這段路上看得到的分區(公尺)
  parallel: 4,   // 行駛中同時下載的分區數
  hurry: 12,     // 開場與跳站時同時下載的分區數,也是每格最多送進顯示卡的份數
};
const LEVEL_DEPTH = 4e-7; // 每個共面層級往後推的深度(裁切空間),約為 24 位元深度的三階

const $ = id => document.getElementById(id);
const clamp = (value, low, high) => Math.min(high, Math.max(low, value));

// loadData(名稱) 取得開場後才載入的資料:sounds、map;loadPart(位置) 取得一個分區或一張貼圖
// network 是 template.html 的下載狀態,trouble() 說明網路有沒有卡住
export async function start(THREE, sceneBuffer, loadData, loadPart, network) {
  THREE.ColorManagement.enabled = false;
  const headerLength = new DataView(sceneBuffer).getUint32(0, true);
  const meta = JSON.parse(new TextDecoder().decode(new Uint8Array(sceneBuffer, 4, headerLength)));
  const floats = ([offset, size]) => new Float32Array(sceneBuffer, 4 + headerLength + offset, size / 4);
  const read = createReader(sceneBuffer, 4 + headerLength);
  const loadImage = async place => {
    const url = URL.createObjectURL(new Blob([await loadPart(place)], { type: 'image/webp' }));
    return new Promise((resolve, reject) => {
      const image = new Image();
      image.onload = () => { URL.revokeObjectURL(url); resolve(image); };
      image.onerror = () => reject(new Error('貼圖無法解碼'));
      image.src = url;
    });
  };

  const renderer = new THREE.WebGLRenderer({ canvas: $('view'), antialias: true, powerPreference: 'high-performance' });
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
  renderer.sortObjects = false; // 重疊的面以先畫的為準,必須依匯出的順序繪製
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0.5, 0.7, 1.0);
  const camera = new THREE.PerspectiveCamera(45, 2, NEAR, FAR);
  const ambient = new THREE.AmbientLight(0xffffff);
  scene.add(ambient);
  const sun = new THREE.PointLight(0xffffff, 0.8 * Math.PI, 0, 0);
  sun.position.set(...LIGHT_POSITION);
  scene.add(sun);
  // farview 物件超出 FAR 的部分在遠景層(1)先畫一次,天空也在這一層;畫完清除深度,近景再照常畫
  const farthest = Math.max(FAR, ...meta.objects.map(object => object.far ?? 0));
  const effects = createEffects(THREE, renderer, scene, sun, ambient);

  const skyTextures = [];
  await Promise.all([...new Set(meta.backgrounds.flatMap(([, background]) => background?.textures ?? []))].map(async index => {
    const texture = skyTextures[index] = new THREE.Texture(await loadImage(meta.textures[index].image));
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
    texture.needsUpdate = true;
  }));

  const sky = createSky(THREE, meta, skyTextures, effects.setSky, farthest);
  scene.add(sky.group);
  const route = createRoute(meta, floats);
  const car = meta.vehicle && createCar(THREE, scene, meta.vehicle, route, meta.track.breaks); // 離鏡頭最近,最先畫
  addTrack(THREE, scene, meta.track, read);
  const zones = createZones(THREE, renderer, scene, meta, route, loadPart, network);

  scene.traverse(part => { if (part.isLight) part.layers.enable(1); });
  const background = scene.background;
  const renderPass = (layer, near, far) => {
    camera.layers.set(layer);
    [camera.near, camera.far] = [near, far];
    camera.updateProjectionMatrix();
    renderer.render(scene, camera);
  };
  function render() {
    if (farthest <= FAR) { renderer.render(scene, camera); return; }
    const shadowPending = renderer.shadowMap.needsUpdate; // 陰影要等近景那次才畫,否則只會有遠景層的物件
    renderer.shadowMap.needsUpdate = false;
    renderPass(1, FAR, farthest);
    renderer.clearDepth();
    renderer.shadowMap.needsUpdate = shadowPending;
    scene.background = null;
    renderer.autoClear = false;
    renderPass(0, NEAR, FAR);
    scene.background = background;
    renderer.autoClear = true;
  }

  const tram = { distance: 0, speed: 0, looping: true };
  const view = { yaw: 0, pitch: 0, zoom: 1 }; // zoom 是望遠倍率
  const sounds = createSounds(meta.sounds);
  const input = bindInput(tram, view, effects, sounds, meta.stations, meta.track, meta.links, car);
  // 顯示卡重置(例如手機切到背景太久)後,已釋放的貼圖與頂點無法復原:重新整理並回到原處
  $('view').addEventListener('webglcontextlost', () => renderer.setAnimationLoop(null));
  const reopen = () => { sessionStorage.setItem('resume', tram.distance); location.reload(); };
  $('view').addEventListener('webglcontextrestored', reopen);
  // 離開頁面時馬上釋放顯示記憶體,不等瀏覽器回收;按「上一頁」回來時重新整理並回到原處
  addEventListener('pagehide', () => { renderer.setAnimationLoop(null); renderer.forceContextLoss(); });
  addEventListener('pageshow', event => { if (event.persisted) reopen(); });
  if (sessionStorage.getItem('resume')) {
    tram.distance = clamp(Number(sessionStorage.getItem('resume')) || 0, 0, route.length);
    sessionStorage.removeItem('resume');
  }
  const minimap = createMinimap(meta, route);
  const hasMap = meta.maps.length > 0 || meta.footprints.sizes.length > 0;
  $('credit').textContent = hasMap ? '地圖載入中…' : meta.credit;
  const link = (text, href) => Object.assign(document.createElement('a'), { textContent: text, href, target: '_blank', rel: 'noopener' });
  for (const [title, author, source, license, licenseUrl, changes] of meta.sounds.credits) {
    const line = document.createElement('div');
    line.append('音效:', link(`「${title}」`, source), ` ${author},`, link(license, licenseUrl), `(${changes})`);
    $('sound-credits').append(line);
  }

  const place = new Float64Array(5);
  function draw() {
    resize(renderer, camera);
    route.at(tram.distance, place);
    const [x, y, z, forwardX, forwardZ] = place;
    if (car) { car.place(tram.distance); car.seat(camera, view); }
    else {
      camera.position.set(x + forwardX * EYE.forward + forwardZ * EYE.left, y + EYE.up,
                          z + forwardZ * EYE.forward - forwardX * EYE.left);
      const yaw = Math.atan2(forwardX, forwardZ) + view.yaw;
      camera.lookAt(camera.position.x + Math.cos(view.pitch) * Math.sin(yaw), camera.position.y + Math.sin(view.pitch),
                    camera.position.z + Math.cos(view.pitch) * Math.cos(yaw));
    }
    sky.update(tram.distance, camera.position);
    effects.update(camera.position);
    render();
    minimap.draw(place, tram.speed === 0);
    $('speed').firstChild.data = `${Math.round(tram.speed * 3.6)} `;
    const station = meta.stations.find(stop => Math.abs(stop.distance - tram.distance) < STATION_RANGE);
    $('station').textContent = station ? station.name : '';
    $('distance').textContent = `${(tram.distance / 1000).toFixed(2)} / ${(route.length / 1000).toFixed(2)} km`;
  }

  // 開場先編譯著色器,並載好起點附近的分區;留到行駛中才編譯會停頓
  async function preload() {
    for (const texture of sky.prepare()) renderer.initTexture(texture);
    const cool = zones.warmUp();
    draw();
    cool();
    const wanted = zones.ahead(tram.distance, ZONES.opening);
    while (!wanted.every(zone => zone.ready)) {
      if (zones.work(tram.distance, 1, true)) draw();
      $('loading').textContent = zones.trouble() || `載入中… ${Math.round(zones.progress(wanted) * 100)}%`;
      await new Promise(resolve => setTimeout(resolve, 8));
    }
    zones.work(tram.distance, 1);
    effects.refresh();
    draw();
    previous = performance.now();
  }

  let previous = performance.now();
  function frame(now) {
    const dt = Math.min((now - previous) / 1000, 0.1);
    previous = now;
    // 跳站後附近還沒載好:遮住畫面並停車,載好才放行
    const blocked = !zones.clearAt(tram.distance);
    if (blocked) tram.speed = 0; else drive(tram, input, route.length, dt, meta.track.breaks, car);
    // 前方還沒載好時,把車速壓在煞得住的範圍內
    const limit = way => Math.sqrt(1.8 * TRAM.brake * zones.clearance(tram.distance, way));
    const fastest = limit(1), slowed = tram.speed > fastest;
    tram.speed = clamp(tram.speed, -limit(-1), fastest);
    zones.work(tram.distance, tram.speed < 0 ? -1 : 1, blocked);
    if (blocked) $('waiting').textContent = zones.trouble() || '正在載入附近的景物…';
    if (blocked === $('waiting').hidden) {
      $('waiting').hidden = !blocked;
      if (!blocked) effects.refresh();
    }
    $('slowed').textContent = slowed ? zones.trouble() || '前方景物載入中…' : '';
    car?.control(input, tram.speed, dt);
    if (camera.zoom !== view.zoom) { // 望遠:約 0.3 秒平滑拉近或拉遠,每格按比例變化
      const ratio = view.zoom / camera.zoom;
      camera.zoom = Math.abs(ratio - 1) < 0.005 ? view.zoom : camera.zoom * ratio ** (1 - Math.exp(-dt * 12));
      camera.updateProjectionMatrix();
    }
    draw();
    // place 是列車在軌道上的位置與朝向;左右聲道依視線方向
    sounds.update(place, Math.atan2(place[3], place[4]) + view.yaw, tram.speed, dt, tram.distance);
  }
  // 聲音與小地圖不影響開車,開場後才載入;失敗時照常行駛
  async function loadLater(name, use) {
    for (let wait = 2000; ; wait *= 2) {
      try { return await use(await loadData(name)); } catch (error) {
        console.warn(`${name} 載入失敗`, error);
        if (wait > 8000) return false;
        await new Promise(resolve => setTimeout(resolve, wait));
      }
    }
  }
  const loadSounds = async buffer => { sounds.load(buffer); return true; };
  const loadMap = async buffer => {
    const maps = [];
    for (const map of meta.maps) maps.push(await cutMap(new Blob([new Uint8Array(buffer, ...map.image)], { type: 'image/webp' }), map));
    await minimap.load(createReader(buffer, 0).outlines(meta.footprints), maps);
    return true;
  };

  await preload();
  renderer.setAnimationLoop(frame);
  $('help').hidden = false;
  $('btn-start').focus();
  const later = Promise.all([
    meta.sounds.files.length ? loadLater('sounds', loadSounds) : true,
    hasMap ? loadLater('map', loadMap).then(done => { $('credit').textContent = done ? meta.credit : '地圖無法載入'; return done; }) : true,
  ]);
  window.trainSim = { meta, network, tram, view, renderer, scene, camera, effects, sounds, minimap, zones, car, later, draw, render }; // 供除錯與自動測試使用
}

// 還原 web_export.py「精簡存放」的資料:數值是與前一列的差,各位元組分開排列
function createReader(buffer, base) {
  const numbers = ({ data: [offset, size], width, scale }) => {
    const source = new Uint8Array(buffer, base + offset, size), count = size / 4 / width;
    const out = new Float32Array(count * width);
    for (let column = 0; column < width; column++) {
      const a = column * 4 * count, b = a + count, c = b + count, d = c + count;
      for (let i = 0, value = 0, o = column; i < count; i++, o += width) {
        const step = source[a + i] | source[b + i] << 8 | source[c + i] << 16 | source[d + i] << 24;
        value += step >>> 1 ^ -(step & 1);
        out[o] = value / scale;
      }
    }
    return out;
  };
  const small = ({ data: [offset, size], width }) => {
    const source = new Int8Array(buffer, base + offset, size), count = size / width, out = new Int8Array(size);
    for (let column = 0; column < width; column++) {
      for (let i = 0, value = 0, o = column; i < count; i++, o += width) out[o] = value += source[column * count + i];
    }
    return out;
  };
  // 依每組的組合把合併過的頂點展開回來
  const expand = ({ patterns, which: [offset, size] }, source, width) => {
    const which = new Uint8Array(buffer, base + offset, size), kept = patterns.map(pattern => Math.max(...pattern) + 1);
    const out = new source.constructor(size * (patterns[0]?.length ?? 0) * width);
    for (let i = 0, from = 0, o = 0; i < size; i++) {
      for (const corner of patterns[which[i]]) for (let k = 0; k < width; k++) out[o++] = source[from + corner * width + k];
      from += kept[which[i]] * width;
    }
    return out;
  };
  const outlines = ({ sizes, points }) => {
    const all = numbers(points);
    let from = 0;
    return sizes.map(size => all.subarray(from, from += size * 2));
  };
  return { numbers, small, expand, outlines };
}

const REVERSE_SPEED = 25 / 3.6; // 倒車按鈕的最高速度(m/s);滾輪不受此限

function drive(tram, input, length, dt, breaks, car) {
  if (tram.held) { // 停在路線終點:放開加速與倒車後再按,才駛入下一條路線
    if (input.go || input.reverse) { tram.speed = 0; return; }
    tram.held = false;
  }
  const from = tram.distance;
  const reversing = input.reverse && !input.go && !input.brake;
  if (input.go) tram.speed += TRAM.accelerate * dt;
  else if (reversing && tram.speed <= 0 && tram.speed >= -REVERSE_SPEED) {
    tram.speed = Math.max(-REVERSE_SPEED, tram.speed - TRAM.accelerate / 2 * dt);
  } else {
    const slowdown = (input.brake || reversing && tram.speed > 0 ? TRAM.brake : TRAM.friction) * dt;
    tram.speed = Math.sign(tram.speed) * Math.max(0, Math.abs(tram.speed) - slowdown);
  }
  tram.speed = clamp(tram.speed, -TRAM.max, TRAM.max);
  tram.distance += tram.speed * dt;
  if (car && length > 0) { car.drive(tram, from); return; }
  const stop = breaks.find(at => from < at - 0.02 && tram.distance >= at - 0.01 || from > at + 0.02 && tram.distance <= at + 0.01);
  if (stop !== undefined) {
    tram.distance = stop + (from < stop ? -0.01 : 0.01); tram.speed = 0; tram.held = true;
    return;
  }
  if (length <= 0 || reversing && tram.distance < 0) tram.distance = tram.speed = 0; // 按倒車退到起點就停,不繞到終點
  else if (tram.looping) tram.distance = ((tram.distance % length) + length) % length;
  else if (tram.distance < 0 || tram.distance > length) {
    tram.distance = clamp(tram.distance, 0, length);
    tram.speed = 0;
  }
}

// --- 路線 ---
function createRoute(meta, floats) {
  const samples = floats(meta.track.path), count = samples.length / 6;
  const angle = meta.start.angle * Math.PI / 180;
  return {
    samples, count, length: count > 1 ? meta.track.length : 0,
    // 把里程換成 [x, y, z, 朝向 x, 朝向 z]
    at(distance, out) {
      if (count < 2) {
        out.set([...meta.start.position, Math.cos(angle), Math.sin(angle)]);
        return;
      }
      let low = 0, high = count - 1;
      while (high - low > 1) {
        const middle = (low + high) >> 1;
        if (samples[middle * 6] <= distance) low = middle; else high = middle;
      }
      const a = low * 6, b = high * 6, span = samples[b] - samples[a];
      const t = span > 0 ? clamp((distance - samples[a]) / span, 0, 1) : 0;
      for (let i = 0; i < 5; i++) out[i] = samples[a + 1 + i] + t * (samples[b + 1 + i] - samples[a + 1 + i]);
      const norm = Math.hypot(out[3], out[4]) || 1;
      out[3] /= norm; out[4] /= norm;
    },
  };
}

// --- 車廂 ---
// 只有底盤與駕駛台的平板車廂,尺寸來自場景的 vehicle 指令。
// 車廂座標:+X 左、+Y 上(由鋼軌頂面起算)、+Z 前,原點在車頭端;下面的 x 都是「離車頭端幾公尺」
const CAR = {
  gap: 0.3,                      // 停在路線兩端時,車身離軌道盡頭幾公尺
  front: 0.95, eye: 1.45,        // 車頭端在列車里程前方幾公尺(與 sound_system.py 相同)、視點離車頭端
  desk: [0.35, 0.95], deskWidth: 1.35, brow: 0.4, // 駕駛台的前後位置、寬度、頂面比視點低多少
  deck: [0x9fabb5, 0x96a2ad], beam: 0x7c8893, dark: 0x3d4751, box: 0x66727e, cover: 0x84919c, console: 0x2f5d7c, seat: 0xa85f36,
};

function createCar(THREE, scene, spec, route, breaks) {
  const { length, width, floor, wheel, wheelbase, spacing, eye, left } = spec;
  const group = new THREE.Group(), color = new THREE.Color(), position = [], normal = [], colors = [];
  const add = (geometry, tint) => {
    const flat = geometry.index ? geometry.toNonIndexed() : geometry;
    position.push(...flat.attributes.position.array); normal.push(...flat.attributes.normal.array);
    color.set(tint);
    for (let i = 0; i < flat.attributes.position.count; i++) colors.push(color.r, color.g, color.b);
  };
  const box = (x0, x1, side, wide, low, high, tint) =>
    add(new THREE.BoxGeometry(wide, high - low, x1 - x0).translate(side, (low + high) / 2, -(x0 + x1) / 2), tint);

  // 底盤:一片片地板與四周的樑
  const lowFloor = wheel > floor - 0.2, sill = lowFloor ? 0.16 : 0.26, plates = Math.round(length / 1.175);
  for (let i = 0; i < plates; i++) box(length * i / plates, length * (i + 1) / plates, 0, width - 0.24, floor - 0.08, floor, CAR.deck[i % 2]);
  for (const side of [-1, 1]) box(0, length, side * (width / 2 - 0.06), 0.12, floor - sill, floor, CAR.beam);
  for (const x of [0, length - 0.12]) box(x, x + 0.12, 0, width - 0.24, floor - sill, floor - 0.08, CAR.beam);
  // 轉向架;低底盤的輪子高出地板,加上輪罩,左右輪之間也沒有車軸
  const bogies = spacing ? [(length - spacing) / 2, (length + spacing) / 2] : [length / 2], radius = wheel / 2;
  for (const x of bogies) {
    for (const side of [-1, 1]) {
      for (const axle of [-1, 1]) add(new THREE.CylinderGeometry(radius, radius, 0.13, 24).rotateZ(Math.PI / 2).translate(side * 0.7525, radius, -(x + axle * wheelbase / 2)), CAR.dark);
      if (lowFloor) box(x - wheelbase / 2 - radius - 0.15, x + wheelbase / 2 + radius + 0.15, side * 0.7525, 0.34, floor, wheel + 0.08, CAR.cover);
      else box(x - wheelbase / 2 - 0.25, x + wheelbase / 2 + 0.25, side * 0.95, 0.12, radius - 0.08, radius + 0.08, CAR.box);
    }
    if (!lowFloor) for (const axle of [-1, 1]) box(x + axle * wheelbase / 2 - 0.07, x + axle * wheelbase / 2 + 0.07, 0, 1.4, radius - 0.07, radius + 0.07, CAR.box);
  }
  if (!lowFloor && spacing > 9) for (const [from, to] of [[0.27, 0.42], [0.46, 0.58], [0.61, 0.74]]) {
    const start = bogies[0], at = part => start + spacing * (part - 0.05);
    box(at(from), at(to), 0, width - 0.7, Math.max(0.3, floor - sill - 0.5), floor - sill, CAR.box);
  }
  // 駕駛台與座椅;低底盤的駕駛座墊高
  const base = floor + (lowFloor ? 0.25 : 0), [x0, x1] = CAR.desk, top = eye - CAR.brow, edge = top - 0.24;
  const room = Math.max(0, width / 2 - 0.06 - CAR.deskWidth / 2), middle = clamp(left * 0.85, -room, room);
  if (lowFloor) box(0.25, 2, middle, Math.min(1.8, width - 0.3), floor, base, CAR.cover);
  const profile = new THREE.Shape([[x0, base], [x0, top], [x0 + 0.22, top], [x1, edge], [x1, edge - 0.1], [x0 + 0.35, edge - 0.18], [x0 + 0.35, base]]
    .map(([x, y]) => new THREE.Vector2(-x, y)));
  add(new THREE.ExtrudeGeometry(profile, { depth: CAR.deskWidth, bevelEnabled: false }).rotateY(-Math.PI / 2).translate(middle + CAR.deskWidth / 2, 0, 0), CAR.console);
  const seat = eye - 0.78;
  box(CAR.eye + 0.08, CAR.eye + 0.16, left, 0.08, base, seat - 0.09, CAR.dark);
  box(CAR.eye - 0.12, CAR.eye + 0.33, left, 0.48, seat - 0.09, seat, CAR.seat);
  box(CAR.eye + 0.27, CAR.eye + 0.36, left, 0.48, seat, seat + 0.5, CAR.seat);

  const geometry = new THREE.BufferGeometry();
  for (const [name, values] of Object.entries({ position, normal, color: colors })) geometry.setAttribute(name, new THREE.Float32BufferAttribute(values, 3));
  // 陰影貼圖每 25 公尺才重畫,車廂會移動,所以只接收陰影、不投射
  const body = new THREE.Mesh(geometry, new THREE.MeshLambertMaterial({ vertexColors: true, fog: false }));
  body.receiveShadow = true;
  group.add(body);

  // 斜面上的車速顯示與兩支手柄:左邊加速、右邊煞車
  const slope = Math.atan2(top - edge, x1 - x0 - 0.22), onPanel = part => [top + (edge - top) * part, -(x0 + 0.22 + (x1 - x0 - 0.22) * part)];
  const canvas = Object.assign(document.createElement('canvas'), { width: 256, height: 128 }), pen = canvas.getContext('2d');
  const texture = new THREE.CanvasTexture(canvas);
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(0.44, 0.22), new THREE.MeshBasicMaterial({ map: texture, fog: false }));
  const [screenY, screenZ] = onPanel(0.42);
  screen.position.set(middle, screenY + 0.006 * Math.cos(slope), screenZ - 0.006 * Math.sin(slope));
  screen.rotation.set(Math.PI / 2 - slope, Math.PI, 0);
  group.add(screen);
  const levers = [1, -1].map(side => {
    const lever = new THREE.Group(), [y, z] = onPanel(0.6);
    lever.add(new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.16, 8).translate(0, 0.07, 0), new THREE.MeshLambertMaterial({ color: 0x20262c, fog: false })),
      new THREE.Mesh(new THREE.SphereGeometry(0.032, 12, 8).translate(0, 0.16, 0), new THREE.MeshLambertMaterial({ color: side > 0 ? 0xe7c14b : 0xc8452f, fog: false })));
    lever.position.set(middle + side * 0.45, y, z);
    group.add(lever);
    return lever;
  });
  let shown = null;
  const showSpeed = speed => {
    if (speed === shown) return;
    shown = speed;
    pen.fillStyle = '#0d1a20'; pen.fillRect(0, 0, 256, 128);
    pen.fillStyle = '#8fe3c4'; pen.textAlign = 'right'; pen.textBaseline = 'middle';
    pen.font = 'bold 92px sans-serif'; pen.fillText(speed, 168, 68);
    pen.font = '26px sans-serif'; pen.fillText('km/h', 244, 92);
    texture.needsUpdate = true;
  };

  scene.add(group);
  // 沿軌道取點;超出所在路線的兩端時,閉合環線繞回另一端,非閉合路線順著端點方向延伸
  const limits = [0, ...breaks, route.length], a = new Float64Array(5), b = new Float64Array(5);
  const routeAt = distance => { // 所在路線的終點是 limits 的第幾個
    const found = limits.findIndex((end, i) => i > 0 && end > distance);
    return found < 0 ? limits.length - 1 : found;
  };
  // 偵測每條路線是否頭尾相接成閉合環線（起終點位置重合且切線同向）
  const closed = limits.map((_, i) => {
    if (!i || limits[i] - limits[i - 1] < 1) return false;
    const low = i === 1 ? limits[0] : limits[i - 1] + 0.02;
    const high = i === limits.length - 1 ? limits[i] : limits[i] - 0.02;
    route.at(low, a); route.at(high, b);
    const dx = (b[0] + b[3] * (limits[i] - high)) - (a[0] - a[3] * (low - limits[i - 1]));
    const dy = b[1] - a[1];
    const dz = (b[2] + b[4] * (limits[i] - high)) - (a[2] - a[4] * (low - limits[i - 1]));
    return Math.hypot(dx, dy, dz) < 0.5 && a[3] * b[3] + a[4] * b[4] > 0.95;
  });
  // 整部車都在第 i 條路線的軌道上時,里程的範圍;閉合環線無盡頭不縮減,路線比車短時不限制
  const span = i => {
    if (closed[i]) return [limits[i - 1], limits[i]];
    const low = limits[i - 1] + length - CAR.front + CAR.gap, high = limits[i] - CAR.front - CAR.gap;
    return low < high ? [low, high] : [limits[i - 1] + 0.01, limits[i] - 0.01];
  };
  const along = (distance, near, out) => {
    const i = routeAt(near);
    if (closed[i]) {
      const start = limits[i - 1], spanLen = limits[i] - start;
      const epsL = i === 1 ? 0 : 0.02, epsR = i === limits.length - 1 ? 0 : 0.02;
      const wrapped = start + ((((distance - start) % spanLen) + spanLen) % spanLen);
      route.at(clamp(wrapped, start + epsL, Math.max(start + epsL, limits[i] - epsR)), out);
      return;
    }
    const low = limits[i - 1] + 0.02, inside = clamp(distance, low, Math.max(low, limits[i] - 0.02)); // 里程是單精度,太靠近分界會取到兩條路線之間
    route.at(inside, out);
    out[0] += out[3] * (distance - inside); out[2] += out[4] * (distance - inside);
  };
  const turn = new THREE.Quaternion(), tilt = new THREE.Euler(0, 0, 0, 'YXZ');
  return {
    group,
    fit(distance) { return clamp(distance, ...span(routeAt(distance))); },
    // 開到路線盡頭就停住(held);放開再按,才從下一條路線的端點出發。閉合環線在 looping 時直接無縫續接
    drive(tram, from) {
      const i = routeAt(from), [low, high] = span(i), way = Math.sign(tram.speed);
      if (!way || (way > 0 ? tram.distance < high : tram.distance > low)) { if (way) tram.leaving = 0; return; }
      if (closed[i] && tram.looping) {
        const spanLen = high - low;
        tram.distance = low + ((((tram.distance - low) % spanLen) + spanLen) % spanLen);
        tram.leaving = 0;
        return;
      }
      const next = i + way, exists = next > 0 && next < limits.length;
      if (way > 0 && !exists && tram.looping) tram.distance = span(1)[0];
      else if (exists && tram.leaving === way) { tram.distance = span(next)[way > 0 ? 0 : 1]; tram.leaving = 0; }
      else { tram.distance = way > 0 ? high : low; tram.speed = 0; tram.held = exists; tram.leaving = way; }
    },
    // 兩組轉向架各在軌道上,車身架在中間;只有一組時順著軌道方向
    place(distance) {
      const center = distance + CAR.front - length / 2, reach = spacing / 2 || 3;
      along(center + reach, distance, a); along(center - reach, distance, b);
      let forwardX = a[0] - b[0], forwardZ = a[2] - b[2];
      const pitch = Math.atan2(a[1] - b[1], Math.hypot(forwardX, forwardZ));
      if (spacing) for (let i = 0; i < 3; i++) a[i] = (a[i] + b[i]) / 2;
      else { along(center, distance, a); [forwardX, forwardZ] = [a[3], a[4]]; }
      group.rotation.set(-pitch, Math.atan2(forwardX, forwardZ), 0, 'YXZ');
      group.position.set(0, 0, length / 2).applyQuaternion(group.quaternion);
      group.position.x += a[0]; group.position.y += a[1] + RAIL_HEIGHT; group.position.z += a[2];
    },
    // 視點固定在駕駛座上,跟著車身轉向與俯仰
    seat(camera, view) {
      camera.position.set(left, eye, -CAR.eye).applyQuaternion(group.quaternion).add(group.position);
      camera.quaternion.copy(group.quaternion).multiply(turn.setFromEuler(tilt.set(view.pitch, view.yaw + Math.PI, 0)));
    },
    control(input, speed, dt) {
      showSpeed(Math.abs(Math.round(speed * 3.6)));
      levers.forEach((lever, i) => { lever.rotation.x += ((i ? input.brake : input.go) * 0.75 - 0.35 - lever.rotation.x) * Math.min(1, dt * 12); });
    },
  };
}

// --- 光影效果 ---
// 所有材質共用:朝太陽看時,霧換成那一側的顏色
const FOG_GLOW = { color: { value: null }, toward: { value: null } };

function createEffects(THREE, renderer, scene, lamp, ambient) {
  FOG_GLOW.color.value = new THREE.Color();
  FOG_GLOW.toward.value = new THREE.Vector3(1, 0, 0);
  // 桌面版的光源是固定位置的燈,離它遠的路段光線幾乎水平;投射陰影需要方向固定的陽光
  const daylight = new THREE.Vector3(...LIGHT_POSITION).normalize(), direction = daylight.clone();
  const sunlight = new THREE.DirectionalLight(0xffffff, SUNLIGHT.direct * Math.PI);
  const shadow = sunlight.shadow, box = shadow.camera;
  sunlight.castShadow = true;
  shadow.mapSize.set(SHADOW.mapSize, SHADOW.mapSize);
  shadow.intensity = SHADOW.strength;
  shadow.normalBias = 3 * SHADOW.radius / SHADOW.mapSize;
  shadow.bias = -0.0002;
  shadow.radius = 2.5; // 柔化邊緣,遮住貼圖解析度造成的鋸齒
  [box.left, box.right, box.bottom, box.top] = [-SHADOW.radius, SHADOW.radius, -SHADOW.radius, SHADOW.radius];
  box.near = 1; box.far = 2 * SHADOW.distance;
  scene.add(sunlight, sunlight.target);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.shadowMap.autoUpdate = false;

  const fog = new THREE.Fog(scene.background.clone(), FOG.near, FOG.far);
  const center = new THREE.Vector3(Infinity, 0, 0);
  const texel = 2 * SHADOW.radius / SHADOW.mapSize;
  const right = new THREE.Vector3(), up = new THREE.Vector3();
  const aim = () => { right.set(0, 1, 0).cross(direction).normalize(); up.crossVectors(direction, right); };
  aim();
  const effects = {
    enabled: false,
    set(enabled) {
      effects.enabled = enabled;
      lamp.visible = !enabled;
      sunlight.visible = enabled;
      ambient.intensity = (enabled ? SUNLIGHT.ambient : AMBIENT) * Math.PI;
      scene.fog = enabled ? fog : null;
      center.x = Infinity;
      $('btn-fx').setAttribute('aria-pressed', enabled);
    },
    toggle() { effects.set(!effects.enabled); },
    refresh() { center.x = Infinity; }, // 下一格重畫陰影
    // 霧的顏色取自天空的地平線,遠處物件才會自然融入背景;sky = { horizon, glow, sun },glow 是太陽那一側的地平線顏色
    setSky(sky) {
      fog.color.copy(sky?.horizon ?? scene.background);
      FOG_GLOW.color.value.copy(sky?.glow ?? fog.color);
      direction.copy(daylight);
      let dusk = 0;
      if (sky?.sun) {
        const [azimuth, elevation] = sky.sun, turn = azimuth * Math.PI / 180, rise = Math.max(elevation, DUSK.lowest) * Math.PI / 180;
        direction.set(-Math.sin(turn) * Math.cos(rise), Math.sin(rise), Math.cos(turn) * Math.cos(rise)); // +X 是西,+Z 是北
        FOG_GLOW.toward.value.set(-Math.sin(turn), 0, Math.cos(turn));
        dusk = clamp((DUSK.below - elevation) / (DUSK.below - DUSK.full), 0, 1);
      }
      const tint = values => values.map(value => 1 + (value - 1) * dusk);
      ambient.color.setRGB(...tint(DUSK.ambient));
      sunlight.color.setRGB(...tint(DUSK.direct));
      lamp.color.copy(sunlight.color);
      aim();
      center.x = Infinity; // 重畫陰影
    },
    update(position) {
      if (!effects.enabled || center.distanceTo(position) < SHADOW.step) return;
      center.copy(position);
      // 對齊陰影貼圖的格子,重畫時陰影邊緣才不會跳動
      const target = sunlight.target.position.copy(center);
      for (const axis of [right, up]) {
        const along = center.dot(axis);
        target.addScaledVector(axis, Math.round(along / texel) * texel - along);
      }
      sunlight.position.copy(target).addScaledVector(direction, SHADOW.distance);
      renderer.shadowMap.needsUpdate = true;
    },
  };
  effects.set(true);
  return effects;
}

// --- 場景物件 ---
function createMaterial(THREE, options, ambientScale = 1, sunlitScale = 1, far = 0) {
  const material = new THREE.MeshLambertMaterial({ side: THREE.DoubleSide, depthFunc: THREE.LessDepth, ...options });
  const patchChunk = (shader, name, changes, stage = 'fragmentShader') => {
    let chunk = THREE.ShaderChunk[name];
    for (const [from, to] of changes) {
      if (!chunk.includes(from)) throw new Error(`Three.js 版本不相容:${name}`);
      chunk = chunk.replace(from, to);
    }
    shader[stage] = shader[stage].replace(`#include <${name}>`, chunk);
  };
  material.onBeforeCompile = shader => {
    // 先減去攝影機位置再旋轉,離原點數公里遠時才不會因精度不足而閃爍(所有物件的頂點都已是世界座標)
    shader.vertexShader = `attribute float level;\n${shader.vertexShader}`;
    patchChunk(shader, 'project_vertex', [['mvPosition = modelViewMatrix * mvPosition;',
      'mvPosition = vec4( mat3( viewMatrix ) * ( mvPosition.xyz - cameraPosition ), 1.0 );']], 'vertexShader');
    // 霧以直線距離計算,轉頭時濃淡才不會改變
    patchChunk(shader, 'fog_vertex', [['vFogDepth = - mvPosition.z;', 'vFogDepth = length( mvPosition.xyz );\n\tvFogWay = transformed - cameraPosition;']], 'vertexShader');
    shader.uniforms.fogGlow = FOG_GLOW.color; shader.uniforms.fogToward = FOG_GLOW.toward;
    shader.vertexShader = `varying vec3 vFogWay;\n${shader.vertexShader}`;
    shader.fragmentShader = `varying vec3 vFogWay;\nuniform vec3 fogGlow, fogToward;\n${shader.fragmentShader}`;
    const fogChanges = [['gl_FragColor.rgb, fogColor,', 'gl_FragColor.rgb, mix( fogColor, fogGlow, pow( 0.5 + 0.5 * dot( normalize( vFogWay ), fogToward ), 1.6 ) ),']];
    if (far > FOG.far) fogChanges.push(['fogFar', far.toFixed(1)]); // farview 物件的霧拉長到它的可視距離
    patchChunk(shader, 'fog_fragment', fogChanges);
    shader.vertexShader = shader.vertexShader.replace('gl_Position = projectionMatrix * mvPosition;',
      `gl_Position = projectionMatrix * mvPosition;\n\tgl_Position.z += level * ${LEVEL_DEPTH} * gl_Position.w;`);
    // 場景常把方塊當成車站或隧道,從內側觀看;與桌面版相同,背面不翻轉法線
    patchChunk(shader, 'normal_fragment_begin', [['gl_FrontFacing ? 1.0 : - 1.0', '1.0']]);
    const ambient = 'vec3 irradiance = getAmbientLightIrradiance( ambientLightColor );';
    patchChunk(shader, 'lights_fragment_begin', [
      // 倍率是為了重現桌面版;開啟光影效果(使用平行光)時,改用 sunlitScale
      [ambient, `${ambient}
        #if NUM_DIR_LIGHTS > 0
          irradiance *= ${sunlitScale.toFixed(4)};
        #else
          irradiance *= ${ambientScale.toFixed(4)};
        #endif`],
      // 陰影在遠處淡出;從內側看的牆面(車站、隧道)不受陰影影響,室內才不會全黑
      ['directionalLightShadow.shadowIntensity,', `directionalLightShadow.shadowIntensity * step( 0.0, dot( normal, vViewPosition ) )
        * ( 1.0 - smoothstep( ${SHADOW.fade.map(value => value.toFixed(1)).join(', ')}, length( vViewPosition ) ) ),`],
    ]);
  };
  material.customProgramCacheKey = () => `ambient${ambientScale},${sunlitScale},${far}`;
  return material;
}

// 在背景執行緒執行(以原始碼文字送過去,不能用到外面的變數):解壓縮並還原成完整頂點
async function unpackZone(bytes) {
  const buffer = await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  const headerLength = new DataView(buffer).getUint32(0, true), read = createReader(buffer, 4 + headerLength);
  return JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, headerLength))).map(({ object, sphere, groups, corners, position, normal, uv }) => ({
    object, sphere, groups,
    position: read.expand(corners, read.numbers(position), 3),
    normal: read.expand(corners, read.small(normal), 4),
    uv: read.expand(corners, read.numbers(uv), 2),
  }));
}

function createUnpacker() {
  const waiting = new Map();
  let worker = null, count = 0;
  const giveUp = () => { // 無法使用背景執行緒時改在頁面上做
    worker = null;
    for (const [, { bytes, resolve }] of waiting) resolve(unpackZone(bytes));
    waiting.clear();
  };
  try {
    const url = URL.createObjectURL(new Blob([`${createReader}\n${unpackZone}\nonmessage = async ({ data: [id, bytes] }) => {
      try {
        const parts = await unpackZone(bytes);
        postMessage([id, parts], parts.flatMap(part => [part.position.buffer, part.normal.buffer, part.uv.buffer]));
      } catch (error) { postMessage([id, null, String(error)]); }
    };`], { type: 'text/javascript' }));
    worker = new Worker(url);
    worker.onmessage = ({ data: [id, parts, error] }) => {
      const { resolve, reject } = waiting.get(id) ?? {};
      waiting.delete(id);
      if (parts) resolve?.(parts); else reject?.(new Error(error));
    };
    worker.onerror = event => { event.preventDefault(); giveUp(); };
  } catch { worker = null; }
  return bytes => {
    if (!worker) return unpackZone(bytes);
    return new Promise((resolve, reject) => {
      waiting.set(++count, { bytes, resolve, reject });
      worker.postMessage([count, bytes]);
    });
  };
}

// 分區:下載、還原、一份一份送進顯示卡,並回答哪段路可以開
function createZones(THREE, renderer, scene, meta, route, loadPart, network) {
  const entries = meta.textures, unpack = createUnpacker();
  // 圖片不翻轉就上傳,改由貼圖座標翻轉:ImageBitmap 不支援上傳時翻轉
  const textures = entries.map(() => {
    const texture = new THREE.Texture();
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
    texture.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy());
    texture.flipY = false; texture.repeat.y = -1; texture.offset.y = 1;
    return texture;
  });
  // 每類物件先占好位置,分區到達的順序才不會影響繪製順序
  const kinds = meta.objects.map(object => {
    const group = new THREE.Group(), materials = new Map();
    group.name = object.kind;
    group.matrixAutoUpdate = false;
    scene.add(group);
    const material = texture => {
      if (!materials.has(texture)) {
        const color = object.kind === 'trees' ? 0.5 : 1; // 樹的漫射光減半,環境光倍率已補回
        materials.set(texture, createMaterial(THREE, texture < 0
          ? { color: new THREE.Color(...object.color).multiplyScalar(color) }
          : { map: textures[texture], color: new THREE.Color(color, color, color), alphaTest: entries[texture].alpha ? 0.5 : 0,
              ...(entries[texture].glow ? { emissive: new THREE.Color().setScalar(entries[texture].glow), emissiveMap: textures[texture] } : {}) }, // 室內燈光
          AMBIENT_SCALE[object.kind], object.kind === 'hills' ? 0.5 : 1 / color, object.far)); // 山丘環境光減半,起伏才明顯
      }
      return materials.get(texture);
    };
    return { object, group, material };
  });
  const createMesh = ({ object: index, sphere: [x, y, z, radius], groups, position, normal, uv }, order) => {
    const { object, material } = kinds[index], geometry = new THREE.BufferGeometry();
    const release = function () { this.array = null; }; // 送進顯示卡後就不必再留一份
    const normals = new THREE.InterleavedBuffer(normal, 4).onUpload(release);
    geometry.setAttribute('position', new THREE.BufferAttribute(position, 3).onUpload(release));
    geometry.setAttribute('normal', new THREE.InterleavedBufferAttribute(normals, 3, 0, true));
    geometry.setAttribute('level', new THREE.InterleavedBufferAttribute(normals, 1, 3, false));
    geometry.setAttribute('uv', new THREE.BufferAttribute(uv, 2).onUpload(release));
    groups.forEach(([first, count], i) => geometry.addGroup(first, count, i));
    geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(x, y, z), radius);
    const mesh = new THREE.Mesh(geometry, groups.map(([, , texture]) => material(texture)));
    mesh.name = object.kind;
    mesh.userData.order = order;
    if (object.far > FAR) mesh.layers.enable(1);
    mesh.castShadow = true;
    mesh.receiveShadow = object.kind !== 'trees'; // 樹是交叉的平面,接收陰影會出現條紋
    mesh.matrixAutoUpdate = false;
    mesh.frustumCulled = false; // 送進顯示卡的那一格一定要畫到,之後才依視野剔除
    return mesh;
  };

  // 沿軌道取樣:每個取樣點看得到哪些分區。軌道不相接處兩側各取一點
  const stops = [], limits = [0, ...meta.track.breaks, route.length], place = new Float64Array(5);
  for (let i = 1; i < limits.length; i++) {
    const from = limits[i - 1] + 0.02, to = Math.max(from, limits[i] - 0.02), steps = Math.ceil((to - from) / ZONES.spacing) || 1;
    for (let k = 0; k <= steps; k++) stops.push(from + (to - from) * k / steps);
  }
  const pending = new Uint16Array(stops.length); // 每個取樣點還缺幾個分區
  const zones = meta.zones.map((entry, order) => ({ ...entry, order, seen: [], ready: false, loading: false, left: 0 }));
  stops.forEach((distance, i) => {
    route.at(distance, place);
    for (const zone of zones) {
      const [minX, minZ, maxX, maxZ] = zone.bounds;
      const gap = Math.hypot(Math.max(minX - place[0], 0, place[0] - maxX), Math.max(minZ - place[2], 0, place[2] - maxZ));
      if (gap > Math.max(FAR, zone.far ?? 0) + ZONES.spacing / 2 + 10) continue; // 車在兩個取樣點之間,最多離其中一點半格
      zone.seen.push(i); pending[i]++;
    }
  });
  const reachable = zones.filter(zone => zone.seen.length); // 全線都看不到的不必下載
  // 里程前後的取樣點 [後, 前]
  const around = distance => {
    let low = 0, high = stops.length - 1;
    while (high - low > 1) { const middle = (low + high) >> 1; if (stops[middle] <= distance) low = middle; else high = middle; }
    return [low, high];
  };

  const queue = [], fetching = new Map(), uploaded = [];
  let active = 0, broken = null, failures = 0, retryAt = 0; // 下載失敗時全部一起等,不各自重試
  const loadTexture = index => {
    if (!fetching.has(index)) fetching.set(index, (async () => {
      const blob = new Blob([await loadPart(entries[index].image)], { type: 'image/webp' });
      const image = await createImageBitmap(blob, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
      const texture = textures[index];
      texture.image = image;
      texture.needsUpdate = true;
      texture.onUpdate = () => { image.close(); texture.onUpdate = null; }; // 解開的圖片很占記憶體
      queue.push({ texture });
      return true;
    })().catch(error => { fetching.delete(index); throw error; }));
    return fetching.get(index);
  };
  const load = async zone => {
    zone.loading = true; active++;
    try {
      // 貼圖先排進佇列,分區才排,顯示時貼圖一定已經到齊
      const [parts] = await Promise.all([loadPart(zone.file).then(unpack), ...zone.textures.map(loadTexture)]);
      zone.left = parts.length; failures = 0; broken = null;
      for (const part of parts) queue.push({ zone, mesh: createMesh(part, zone.order), group: kinds[part.object].group });
    } catch (error) {
      console.warn('分區載入失敗', error);
      broken = error; zone.loading = false;
      if (performance.now() >= retryAt) retryAt = performance.now() + Math.min(8000, 1000 * 2 ** failures++);
    }
    active--;
  };
  // 離目前位置多遠才看得到:行進方向優先,後方的距離乘 3;繞回起點也算前方
  const cost = (zone, distance, way) => {
    let best = Infinity;
    for (const i of zone.seen) {
      const gap = (stops[i] - distance) * way;
      best = Math.min(best, gap >= -ZONES.spacing ? Math.max(0, gap) : Math.min(-gap * 3, gap + route.length));
    }
    return best;
  };
  return {
    list: zones,
    clearAt(distance) { const [low, high] = around(distance); return !pending[low] && !pending[high]; },
    // 往 way 方向還能開多遠,才會看到沒載好的分區
    clearance(distance, way) {
      const [low, high] = around(distance);
      if (way > 0) { for (let i = high + 1; i < stops.length; i++) if (pending[i]) return Math.max(0, stops[i - 1] - distance - ZONES.margin); }
      else for (let i = low - 1; i >= 0; i--) if (pending[i]) return Math.max(0, distance - stops[i + 1] - ZONES.margin);
      return Infinity;
    },
    ahead(distance, length) {
      const [low] = around(distance), high = around(Math.min(distance + length, stops.at(-1)))[1];
      return zones.filter(zone => zone.seen.some(i => i >= low && i <= high));
    },
    progress(wanted) {
      const images = new Set(wanted.flatMap(zone => zone.textures));
      const done = wanted.filter(zone => zone.ready).length + [...images].filter(index => textures[index].version > 0).length;
      return wanted.length ? done / (wanted.length + images.size) : 1;
    },
    // 下載出問題時給使用者看的說明
    trouble() {
      if (broken?.status === 404) return '網站已更新,請重新整理。';
      return network?.trouble() || (broken ? '網路不穩,重新嘗試中…' : '');
    },
    // 每格呼叫一次:補下載,並送一份進顯示卡(hurry 時多送幾份);返回這一格是否有東西要畫
    work(distance, way, hurry = false) {
      for (const { zone, mesh } of uploaded.splice(0)) { // 上一格已畫過
        mesh.frustumCulled = true;
        if (--zone.left) continue;
        zone.ready = true;
        for (const i of zone.seen) pending[i]--;
      }
      if (active < (hurry ? ZONES.hurry : ZONES.parallel) && performance.now() >= retryAt) {
        const idle = reachable.filter(zone => !zone.loading).map(zone => [cost(zone, distance, way), zone]);
        idle.sort((a, b) => a[0] - b[0]);
        for (const [, zone] of idle.slice(0, (hurry ? ZONES.hurry : ZONES.parallel) - active)) load(zone);
      }
      const count = Math.min(queue.length, hurry ? ZONES.hurry : 1);
      for (const { texture, zone, mesh, group } of queue.splice(0, count)) {
        if (texture) { renderer.initTexture(texture); continue; }
        group.add(mesh);
        group.children.sort((a, b) => a.userData.order - b.userData.order);
        uploaded.push({ zone, mesh });
      }
      return count > 0;
    },
    // 每種著色器各畫一個看不見的三角形,行駛中就不必再編譯;返回清除用的函數
    warmUp() {
      const added = kinds.map(({ object, group }, index) => {
        const variants = new Map(object.textures.map(texture => [texture < 0 ? '' : `${entries[texture].alpha},${entries[texture].glow > 0}`, texture]));
        const mesh = createMesh({
          object: index, sphere: [0, 0, 0, 0], groups: [...variants.values()].map(texture => [0, 3, texture]),
          position: new Float32Array(9), normal: new Int8Array(12), uv: new Float32Array(6),
        }, -1);
        group.add(mesh);
        return () => { group.remove(mesh); mesh.geometry.dispose(); };
      });
      return () => added.forEach(remove => remove());
    },
  };
}

function addTrack(THREE, scene, track, read) {
  const add = (object, name, receiveShadow = false) => { object.name = name; object.receiveShadow = receiveShadow; object.frustumCulled = false; object.matrixAutoUpdate = false; scene.add(object); };
  const withUpNormals = positions => {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    const normals = new Float32Array(positions.length);
    for (let i = 1; i < normals.length; i += 3) normals[i] = 1;
    geometry.setAttribute('normal', new THREE.BufferAttribute(normals, 3));
    return geometry;
  };
  const ballast = read.expand(track.ballastCorners, read.numbers(track.ballast), 3), rails = read.numbers(track.rails);
  if (!ballast.length) return;
  add(new THREE.Mesh(withUpNormals(ballast), createMaterial(THREE, { color: new THREE.Color(...track.ballastColor) }, AMBIENT_SCALE.track)), 'ballast', true);

  // 近處是有寬度的軌條,遠處不足一個像素時由線條補上
  for (let i = 1; i < rails.length; i += 3) rails[i] += 0.1; // 軌頂高出道床
  const strips = new Float32Array(rails.length * 3), webs = new Float32Array(rails.length * 6), webNormals = new Float32Array(webs.length);
  for (let i = 0, o = 0, k = 0; i < rails.length; i += 6) {
    const dx = rails[i + 3] - rails[i], dz = rails[i + 5] - rails[i + 2], norm = Math.hypot(dx, dz) || 1;
    const sx = -dz / norm * RAIL_WIDTH / 2, sz = dx / norm * RAIL_WIDTH / 2;
    for (const [end, side] of [[0, 1], [3, 1], [0, -1], [0, -1], [3, 1], [3, -1]]) {
      strips[o++] = rails[i + end] + sx * side; strips[o++] = rails[i + end + 1]; strips[o++] = rails[i + end + 2] + sz * side;
    }
    // 兩側的軌腰:外側面朝外
    for (const side of [1, -1]) for (const [end, low] of side > 0 ? [[0, 0], [0, 1], [3, 0], [3, 0], [0, 1], [3, 1]] : [[0, 0], [3, 0], [0, 1], [3, 0], [3, 1], [0, 1]]) {
      webNormals[k] = -dz / norm * side; webNormals[k + 2] = dx / norm * side;
      webs[k++] = rails[i + end] + sx * side; webs[k++] = rails[i + end + 1] - low * RAIL_HEIGHT; webs[k++] = rails[i + end + 2] + sz * side;
    }
  }
  const railColor = new THREE.Color(...track.railColor);
  add(new THREE.Mesh(withUpNormals(strips), createMaterial(THREE, { color: railColor }, AMBIENT_SCALE.track)), 'rails', true);
  const webGeometry = new THREE.BufferGeometry(), webMaterial = createMaterial(THREE, { color: new THREE.Color(...RAIL_RUST) }, AMBIENT_SCALE.track);
  webGeometry.setAttribute('position', new THREE.BufferAttribute(webs, 3));
  webGeometry.setAttribute('normal', new THREE.BufferAttribute(webNormals, 3));
  webMaterial.side = THREE.DoubleSide;
  add(new THREE.Mesh(webGeometry, webMaterial), 'rail-webs', true);
  const lines = new THREE.BufferGeometry();
  lines.setAttribute('position', new THREE.BufferAttribute(rails, 3));
  add(new THREE.LineSegments(lines, new THREE.LineBasicMaterial({ color: railColor })), 'rail-lines');
}

// --- 天空 ---
function createSky(THREE, meta, textures, onSky, farthest) {
  // 天空貼圖在地平線附近(略高於中線)的平均顏色
  const horizonColor = (background, from = 0, span = 1) => {
    const sides = background.type === 'skydome' ? background.textures : [0, 1, 4, 5].map(face => background.textures[face]);
    const context = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d');
    const total = [0, 0, 0];
    for (const index of sides) {
      const image = textures[index].image;
      context.imageSmoothingQuality = 'high';
      context.drawImage(image, image.width * from, image.height * 0.44, image.width * span, image.height * 0.06, 0, 0, 1, 1);
      context.getImageData(0, 0, 1, 1).data.forEach((value, channel) => { if (channel < 3) total[channel] += value / 255 / sides.length; });
    }
    return new THREE.Color(...total);
  };
  // 有太陽時分成兩側取色:太陽左右各 30 度,以及背對太陽的半邊
  const describe = background => {
    if (!background?.sun) return background && { horizon: horizonColor(background) };
    const middle = ((180 - background.sun[0] + 360) % 360) / 360, side = from => horizonColor(background, clamp(from, 0, 0.75), 0.25);
    return { horizon: side((middle + 0.5) % 1 - 0.125), glow: horizonColor(background, clamp(middle - 1 / 12, 0, 5 / 6), 1 / 6), sun: background.sun };
  };
  const group = new THREE.Group(), cache = new Map();
  if (farthest > FAR) group.scale.setScalar(farthest / 180); // 在遠景那次畫,天空盒的角(173)也要在遠平面內
  const flat = map => new THREE.MeshBasicMaterial({ map, side: THREE.DoubleSide, depthTest: false, depthWrite: false, fog: false });
  const build = background => {
    const parts = background.textures.map(index => {
      const texture = textures[index].clone();
      texture.wrapS = texture.wrapT = THREE.ClampToEdgeWrapping;
      return texture;
    });
    let mesh;
    if (background.type === 'skydome') {
      // 與 gluSphere(繞 X 軸 -90°)相同的貼圖方向:u=0 在 -Z,往 -X 增加
      const across = 64, down = 32, positions = [], uvs = [], indices = [];
      for (let j = 0; j <= down; j++) for (let i = 0; i <= across; i++) {
        const longitude = 2 * Math.PI * i / across, polar = Math.PI * j / down;
        positions.push(-100 * Math.sin(polar) * Math.sin(longitude), 100 * Math.cos(polar), -100 * Math.sin(polar) * Math.cos(longitude));
        uvs.push(i / across, 1 - j / down);
        if (i < across && j < down) {
          const a = j * (across + 1) + i, b = a + across + 1;
          indices.push(a, b, a + 1, a + 1, b, b + 1);
        }
      }
      const geometry = new THREE.BufferGeometry();
      geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
      geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
      geometry.setIndex(indices);
      mesh = new THREE.Mesh(geometry, flat(parts[0]));
    } else {
      // 六面天空盒,順序為 +X -X +Y -Y +Z -Z;每面的 [右, 上] 方向取自 OpenGL cube map 的規定
      const faces = [[[1, 0, 0], [0, 0, -1], [0, -1, 0]], [[-1, 0, 0], [0, 0, 1], [0, -1, 0]],
                     [[0, 1, 0], [1, 0, 0], [0, 0, 1]], [[0, -1, 0], [1, 0, 0], [0, 0, -1]],
                     [[0, 0, 1], [1, 0, 0], [0, -1, 0]], [[0, 0, -1], [-1, 0, 0], [0, -1, 0]]];
      mesh = new THREE.Group();
      faces.forEach(([center, right, down], face) => {
        const positions = [], uvs = [];
        for (const [s, t] of [[0, 0], [1, 0], [1, 1], [0, 0], [1, 1], [0, 1]]) {
          for (let k = 0; k < 3; k++) positions.push(100 * (center[k] + (2 * s - 1) * right[k] + (2 * t - 1) * down[k]));
          uvs.push(s, 1 - t); // t 由圖片上緣往下
        }
        const geometry = new THREE.BufferGeometry();
        geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
        geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
        mesh.add(new THREE.Mesh(geometry, flat(parts[face])));
      });
    }
    mesh.traverse(part => { part.frustumCulled = false; if (farthest > FAR) part.layers.set(1); });
    return mesh;
  };
  const get = background => {
    const key = JSON.stringify(background);
    if (!cache.has(key)) cache.set(key, build(background));
    return cache.get(key);
  };
  let active;
  return {
    group,
    // 建好全線的天空,返回用到的貼圖
    prepare() {
      const maps = [];
      for (const [, background] of meta.backgrounds) if (background) get(background).traverse(part => { if (part.material) maps.push(part.material.map); });
      return maps;
    },
    update(distance, position) {
      group.position.copy(position);
      let current = meta.backgrounds[0][1];
      for (const [from, background] of meta.backgrounds.slice(1)) if (distance >= from) current = background;
      if (current === active) return;
      active = current;
      group.clear();
      onSky(describe(current));
      if (!current) return;
      group.add(get(current));
    },
  };
}

function resize(renderer, camera) {
  const canvas = renderer.domElement, width = canvas.clientWidth, height = canvas.clientHeight;
  if (!width || !height || (canvas.userWidth === width && canvas.userHeight === height)) return;
  canvas.userWidth = width; canvas.userHeight = height;
  renderer.setSize(width, height, false);
  camera.aspect = width / height;
  // 直式螢幕加大垂直視角,左右才不會太窄
  const half = Math.tan(Math.PI / 8);
  camera.fov = clamp(2 * Math.atan(half / Math.min(1, camera.aspect)) * 180 / Math.PI, 45, 75);
  camera.updateProjectionMatrix();
}

// --- 小地圖(+X 向左、+Z 向上,與桌面版相同) ---
// 底圖切成小塊並先解碼,烘焙時只用到附近幾塊;整張底圖一次送進顯示卡會停頓
// 從 Blob 解碼才不會占用主執行緒(由 <img> 轉換時會卡住約 0.1 秒);切塊也分批做,行駛中不會停頓
async function cutMap(blob, { leftX, topZ, width, height }) {
  const whole = await createImageBitmap(blob), tiles = [];
  const unitX = width / whole.width, unitZ = height / whole.height;
  for (let top = 0; top < whole.height; top += MAP_TILE) for (let left = 0; left < whole.width; left += MAP_TILE) {
    // 往右、往下多切一些,與下一塊重疊,接縫才不會透出底色
    const w = Math.min(MAP_TILE + MAP_OVERLAP, whole.width - left), h = Math.min(MAP_TILE + MAP_OVERLAP, whole.height - top);
    const x = leftX - left * unitX, z = topZ - top * unitZ;
    tiles.push({ bitmap: await createImageBitmap(whole, left, top, w, h), minX: x - w * unitX, maxX: x, minZ: z - h * unitZ, maxZ: z });
  }
  whole.close();
  return tiles;
}

function createMinimap(meta, route) {
  const canvas = $('map'), context = canvas.getContext('2d');
  const branches = new Path2D(), mains = [];
  // 輪廓依位置分塊:全線有數萬個,放進同一條 Path2D 時建立很慢,每次也得全部描邊
  const blocks = new Map();
  let maps = [], version = 0; // 底圖與輪廓在開場後才到,到齊時版本加一,重新烘焙
  const addOutline = outline => {
    const key = `${Math.floor(outline[0] / FOOTPRINT_BLOCK)},${Math.floor(outline[1] / FOOTPRINT_BLOCK)}`;
    if (!blocks.has(key)) blocks.set(key, { path: new Path2D(), minX: Infinity, maxX: -Infinity, minZ: Infinity, maxZ: -Infinity });
    const block = blocks.get(key);
    for (let i = 0; i < outline.length; i += 2) {
      const x = outline[i], z = outline[i + 1];
      block.path[i ? 'lineTo' : 'moveTo'](-x, -z);
      block.minX = Math.min(block.minX, x); block.maxX = Math.max(block.maxX, x);
      block.minZ = Math.min(block.minZ, z); block.maxZ = Math.max(block.maxZ, z);
    }
    block.path.closePath();
  };
  // 路線每 ROUTE_CHUNK 點一段,只畫附近的;相鄰兩段共用端點才會相連
  // 場景可有多條路線(多個 start),行駛時首尾相接,但地圖上不連線:位置跳動超過里程差就另起一筆
  for (let start = 0; start < route.count - 1; start += ROUTE_CHUNK) {
    const part = { path: new Path2D(), minX: Infinity, maxX: -Infinity, minZ: Infinity, maxZ: -Infinity };
    for (let i = start; i <= Math.min(start + ROUTE_CHUNK, route.count - 1); i++) {
      const [d, x, , z] = route.samples.subarray(i * 6), [d0, x0, , z0] = route.samples.subarray(Math.max(i - 1, 0) * 6);
      part.path[i > start && Math.hypot(x - x0, z - z0) < d - d0 + 1 ? 'lineTo' : 'moveTo'](-x, -z);
      part.minX = Math.min(part.minX, x); part.maxX = Math.max(part.maxX, x);
      part.minZ = Math.min(part.minZ, z); part.maxZ = Math.max(part.maxZ, z);
    }
    mains.push(part);
  }
  for (const points of meta.track.branches) points.forEach(([x, z], i) => branches[i ? 'lineTo' : 'moveTo'](-x, -z));
  let range = 400;
  const zoom = factor => { range = clamp(range * factor, 50, 5000); };
  canvas.addEventListener('wheel', event => { event.preventDefault(); zoom(event.deltaY > 0 ? 1.2 : 1 / 1.2); }, { passive: false });
  // 滑鼠鎖定時游標移不到小地圖上,用與桌面版相同的按鍵縮放
  addEventListener('keydown', event => {
    if (event.code !== 'PageUp' && event.code !== 'PageDown') return;
    event.preventDefault();
    zoom(event.code === 'PageUp' ? 1 / 1.2 : 1.2);
  });
  // 觸控:點一下切換範圍
  canvas.addEventListener('click', () => { range = range < 300 ? 400 : range < 1000 ? 1500 : range < 3000 ? 5000 : 200; });
  // 烘焙:底圖、輪廓與路線先畫到比畫面大的圖層,每格只貼上
  // 快開出範圍前就開始畫下一張,一格只畫一小步,畫完才換上;一次畫完會停頓約 0.1 秒
  const createLayer = () => {
    const image = document.createElement('canvas');
    return { image, context: image.getContext('2d'), x: 0, z: 0, size: 0, range: 0, steps: [] };
  };
  let baked = createLayer(), next = createLayer();
  function plan(layer, x, z, size) {
    const { image, context: target } = layer, width = size * BAKE_SPAN, scale = size / range;
    const line = (path, color, thickness) => () => {
      target.lineJoin = 'round'; target.lineWidth = thickness * size / 200 / scale; target.strokeStyle = color; target.stroke(path);
    };
    const reach = range * BAKE_SPAN / 2 + 3 * size / 200 / scale;
    const near = ({ minX, maxX, minZ, maxZ }) => maxX > x - reach && minX < x + reach && maxZ > z - reach && minZ < z + reach;
    Object.assign(layer, { x, z, size, range, version });
    layer.steps = [
      () => {
        if (image.width !== width) image.width = image.height = width;
        target.setTransform(1, 0, 0, 1, 0, 0);
        target.fillStyle = '#39424c';
        target.fillRect(0, 0, width, width);
        target.setTransform(scale, 0, 0, scale, width / 2 + x * scale, width / 2 + z * scale);
      },
      ...maps.flat().filter(near).map(({ bitmap, minX, maxX, minZ, maxZ }) => () => target.drawImage(bitmap, -maxX, -maxZ, maxX - minX, maxZ - minZ)),
      // 只畫輪廓:當作地面使用的大方塊填色會蓋住底圖
      ...[...blocks.values()].filter(near).map(({ path }) => line(path, 'rgba(120, 60, 215, .8)', 1)),
      line(branches, '#ff8000', 2.5),
      ...mains.filter(near).map(({ path }) => line(path, '#ff2a2a', 2.5)),
    ];
  }
  function bake(x, z, size, parked) {
    const margin = range * (BAKE_SPAN - 1) / 2;
    const fits = (layer, part) => layer.size === size && layer.range === range
      && Math.max(Math.abs(x - layer.x), Math.abs(z - layer.z)) <= margin * part;
    const ready = part => next.version === version && fits(next, part);
    if (!fits(baked, 0.98)) { // 剛開始、跳站或縮放:立刻畫完
      if (!ready(0.98)) plan(next, x, z, size);
      while (next.steps.length) next.steps.shift()();
    } else if (baked.version === version && fits(baked, BAKE_EARLY)) return;
    else if (!ready(BAKE_EARLY)) plan(next, x, z, size);
    else {
      const until = performance.now() + (parked ? BAKE_BUDGET : 0);
      do next.steps.shift()?.(); while (next.steps.length && performance.now() < until);
    }
    if (!next.steps.length) [baked, next] = [next, baked];
  }
  return {
    // 輪廓有數萬個,分批建立,每批只占幾毫秒,行駛中才不會停頓
    async load(footprints, tiles) {
      let since = performance.now();
      for (const outline of footprints) {
        addOutline(outline);
        if (performance.now() - since > 4) {
          await new Promise(resolve => setTimeout(resolve));
          since = performance.now();
        }
      }
      maps = tiles;
      version++;
    },
    draw([x, , z, forwardX, forwardZ], parked) {
      const size = Math.round(canvas.clientWidth * Math.min(devicePixelRatio, 2));
      if (!size) return;
      if (canvas.width !== size) canvas.width = canvas.height = size;
      bake(x, z, size, parked);
      const scale = size / range, layer = baked.image, corner = (size - layer.width) / 2;
      context.setTransform(1, 0, 0, 1, 0, 0);
      // 對齊整數像素,底圖才不會變模糊
      context.drawImage(layer, Math.round(corner + (x - baked.x) * scale), Math.round(corner + (z - baked.z) * scale));
      const unit = size / 200;
      context.setTransform(unit, 0, 0, unit, size / 2, size / 2);
      context.rotate(Math.atan2(-forwardX, forwardZ));
      context.beginPath();
      context.moveTo(0, -10); context.lineTo(7, 8); context.lineTo(0, 4); context.lineTo(-7, 8); context.closePath();
      context.fillStyle = '#ffcf4a'; context.fill();
      context.lineWidth = 1.5; context.strokeStyle = '#1b1b1b'; context.stroke();
    },
  };
}

// --- 聲音 ---
// 音量、左右聲道與行駛聲的算法與 sound_system.py 相同,修改時兩邊要一起改
const MAX_SOURCES = 12;
const MAX_STEP = 20; // 一格內移動超過這個距離視為跳站,不播岔軌聲

// vvvf 為場景的馬達聲設定,modes 由高速排到低速
function motorNote(speed, vvvf) {
  const mode = vvvf.modes.find(([start]) => speed >= start);
  if (mode) return mode[2] + (mode[3] - mode[2]) * Math.min(1, (speed - mode[0]) / (mode[1] - mode[0]));
  return vvvf.notes[Math.min(Math.floor(speed / vvvf.step), vvvf.notes.length - 1)];
}

function createSounds(data) {
  const buffers = [], playing = new Map(), armed = new Set(), vehicle = {};
  let context = null, master = null, bytes = null, lastDistance = null, lastSpeed = 0, acceleration = 0;
  const sounds = {
    enabled: true, playing, jointCount: 0,
    get state() { return context ? context.state : 'none'; },
    toggle() {
      sounds.enabled = !sounds.enabled;
      $('btn-sound').setAttribute('aria-pressed', sounds.enabled);
      unlock();
      if (master) master.gain.setTargetAtTime(sounds.enabled ? 1 : 0, context.currentTime, 0.05);
    },
    update,
    load(buffer) { bytes = buffer; decode(); },
  };
  data.sources.forEach((source, i) => { if (!source[6]) armed.add(i); });

  // 音檔在開場後才到,也可能比使用者的第一次操作晚;兩者都有了才解碼
  function decode() {
    if (!context || !bytes) return;
    data.files.forEach(([offset, size], i) => {
      context.decodeAudioData(bytes.slice(offset, offset + size))
        .then(decoded => { buffers[i] = decoded; }, error => console.warn('音效無法解碼', error));
    });
    bytes = null;
  }

  // 瀏覽器規定使用者操作過頁面後才能出聲
  function unlock() {
    if (!context) {
      context = new AudioContext();
      master = context.createGain();
      master.gain.value = sounds.enabled ? 1 : 0;
      master.connect(context.destination);
      decode();
    }
    if (context.state === 'suspended' && !document.hidden) context.resume();
  }
  for (const type of ['pointerup', 'keydown', 'touchend']) addEventListener(type, unlock);
  // 切到其他分頁時畫面停止更新,聲音也一起停
  document.addEventListener('visibilitychange', () => { if (context) document.hidden ? context.suspend() : context.resume(); });

  function play(file, loop) {
    const node = context.createBufferSource(), gain = context.createGain(), pan = context.createStereoPanner();
    node.buffer = buffers[file]; node.loop = loop; gain.gain.value = 0;
    node.connect(gain).connect(pan).connect(master);
    node.start();
    return { node, gain: gain.gain, pan: pan.pan, rate: node.playbackRate, ended: false };
  }
  const glide = (param, value) => param.setTargetAtTime(value, context.currentTime, 0.04);

  function update(place, yaw, speed, dt, distance) {
    const before = lastDistance;
    lastDistance = distance;
    if (!context || context.state !== 'running') return;
    const forwardX = Math.sin(yaw), forwardZ = Math.cos(yaw), heard = [];
    data.sources.forEach(([, x, y, z, radius, volume, loop], i) => {
      const dx = x - place[0], dy = y - place[1], dz = z - place[2], distance = Math.hypot(dx, dy, dz);
      if (distance >= radius) { if (!loop) armed.add(i); return; }
      const side = forwardX * dz - forwardZ * dx; // 朝向的右側為 (-z, x)
      heard.push([i, volume * (1 - distance / radius) ** 2, 0.7 * side / Math.max(distance, 5)]);
    });
    heard.sort((a, b) => b[1] - a[1]).length = Math.min(heard.length, MAX_SOURCES);
    const audible = new Set(heard.map(([i]) => i));
    for (const [i, voice] of playing) {
      if (voice.ended) playing.delete(i);
      else if (!audible.has(i) && data.sources[i][6]) {
        glide(voice.gain, 0); voice.node.stop(context.currentTime + 0.3); playing.delete(i);
      }
    }
    for (const [i, level, pan] of heard) {
      const [file, , , , , , loop] = data.sources[i];
      let voice = playing.get(i);
      if (!voice) {
        if (!buffers[file] || !loop && !armed.delete(i)) continue;
        voice = play(file, loop);
        voice.node.onended = () => { voice.ended = true; };
        playing.set(i, voice);
      }
      glide(voice.gain, level); glide(voice.pan, clamp(pan, -1, 1));
    }
    updateVehicle(Math.abs(speed), dt);
    playJoints(before, distance, Math.abs(speed));
  }

  // 車輪壓過岔軌的尖軌與岔心;axles 是各車軸到駕駛位置的距離與音量倍率
  function playJoints(before, after, speed) {
    if (before === null || before === after || Math.abs(after - before) > MAX_STEP) return;
    const low = Math.min(before, after), high = Math.max(before, after), strength = 0.55 + 0.45 * Math.min(1, speed / 20);
    for (const [offset, axleLevel] of data.axles) for (const [station, level, file] of data.joints) {
      if (!buffers[file] || station + offset <= low || station + offset > high) continue;
      const voice = play(file, false);
      voice.gain.value = level * axleLevel * strength;
      voice.rate.value = 0.94 + 0.12 * ((sounds.jointCount++ * 0.618) % 1); // 每一輪的音高略有不同
    }
  }

  function updateVehicle(speed, dt) {
    if (dt > 0) acceleration += (clamp((speed - lastSpeed) / dt, -4, 4) - acceleration) * Math.min(1, dt * 6);
    lastSpeed = speed;
    const effort = Math.min(1, Math.abs(acceleration) / 2);
    const levels = {
      roll: 0.75 * Math.min(1, speed / 25) ** 0.8,
      motor: Math.min(1, speed / 0.15) * (0.03 + 0.4 * effort) * Math.max(0.3, 1 - speed / 40),
      brake: 0.22 * clamp(-acceleration - 1.5, 0, 1) * Math.min(1, speed) * Math.max(0, 1 - speed / 14),
    };
    for (const [name, level] of Object.entries(levels)) {
      if (!data.vehicle[name]) continue;
      const [file, volume] = data.vehicle[name];
      if (!buffers[file]) continue;
      const voice = vehicle[name] = vehicle[name] || play(file, true);
      glide(voice.gain, level * volume);
      if (name === 'motor') voice.rate.setTargetAtTime(data.vvvf.base * 2 ** (motorNote(speed, data.vvvf) / 12), context.currentTime, 0.012);
    }
    sounds.levels = levels;
    sounds.note = motorNote(speed, data.vvvf);
  }
  return sounds;
}

// --- 操作 ---
function bindInput(tram, view, effects, sounds, stations, track, links, car) {
  const input = { go: false, brake: false, reverse: false };
  const held = { go: new Set(), brake: new Set(), reverse: new Set() };
  const press = (action, source, down) => {
    held[action][down ? 'add' : 'delete'](source);
    input[action] = held[action].size > 0;
    $(`btn-${action}`).classList.toggle('held', input[action]);
  };
  const park = distance => { tram.distance = car ? car.fit(distance) : distance; tram.speed = 0; };
  const releaseAll = () => {
    for (const action of ['go', 'brake', 'reverse']) for (const source of [...held[action]]) press(action, source, false);
  };
  const lookAhead = () => { view.yaw = view.pitch = 0; };
  // 跳到下一站(step = 1)或上一站(step = -1)的月台中央並停車,過了頭尾就繞回另一端
  const jumpStation = step => {
    if (!stations.length) return;
    const ahead = stations.filter(stop => (stop.distance - tram.distance) * step > 5);
    const stop = step > 0 ? ahead[0] || stations[0] : ahead.at(-1) || stations.at(-1);
    park(stop.distance); lookAhead();
  };
  // 選站面板:依軌道不相接處分成數條路線,各列出經過的車站
  const picker = $('stations'), limits = [0, ...track.breaks, track.length];
  // 網址可以指定開場的車站:?station=站名(「站」字可省略),同名的車站再用 &to=終點站名 選方向
  const query = new URLSearchParams(location.search), plain = name => (name || '').trim().replace(/台/g, '臺').replace(/站$/, '');
  const wanted = stations.filter(stop => plain(stop.name) === plain(query.get('station')));
  if (wanted.length) {
    const terminal = stop => stations.filter(other => other.distance < limits.find(end => end > stop.distance)).at(-1);
    tram.distance = (wanted.find(stop => plain(terminal(stop).name) === plain(query.get('to'))) || wanted[0]).distance;
  }
  park(tram.distance);
  const titles = {};
  // 同一個網站裡的其他路線,各自是一頁;放在最上面,不必捲動就看得到
  if (links.length) {
    const title = document.createElement('h2'), list = document.createElement('div');
    title.textContent = '切換到其他路線';
    for (const { title: text, href } of links) list.append(Object.assign(document.createElement('a'), { textContent: text, href }));
    picker.append(title, list);
  }
  limits.slice(1).forEach((end, i) => {
    const stops = stations.filter(stop => stop.distance >= limits[i] && stop.distance < end);
    if (stops.length < 2) return;
    const title = document.createElement('h2'), list = document.createElement('div');
    const text = `${stops[0].name} → ${stops.at(-1).name}`, count = titles[text] = (titles[text] || 0) + 1;
    title.textContent = count > 1 ? `${text}(第 ${count} 條軌道)` : text;
    for (const stop of stops) {
      const button = document.createElement('button');
      button.type = 'button'; button.textContent = stop.name;
      button.addEventListener('click', () => {
        park(stop.distance); lookAhead(); togglePicker();
      });
      list.append(button);
    }
    picker.append(title, list);
  });
  // 開啟選站面板時放開鎖定的滑鼠,才點得到車站;關閉時還原
  let relock = false;
  const togglePicker = () => {
    if (!picker.childElementCount) return;
    picker.hidden = !picker.hidden;
    if (!picker.hidden) {
      relock = isLocked();
      if (relock) document.exitPointerLock();
    } else if (relock) { relock = false; lockMouse(); }
  };
  // 望遠:依序換到下一個倍率,最後回到 1 倍
  const cycleZoom = () => {
    view.zoom = ZOOMS[(ZOOMS.indexOf(view.zoom) + 1) % ZOOMS.length];
    $('btn-zoom').firstChild.data = view.zoom > 1 ? `望遠 ${view.zoom}×` : '望遠';
    $('btn-zoom').setAttribute('aria-pressed', view.zoom > 1);
  };
  const toggleMap = () => { $('mapbox').hidden = !$('mapbox').hidden; };
  // 按鈕與車速分三段循環:都顯示 → 只留速度與站名 → 都隱藏(小地圖由 toggleMap 獨立開關);各段隱藏哪些元件寫在 template.html 的樣式
  const displays = ['all', 'info', 'none'];
  const cycleDisplay = () => {
    const { dataset } = document.body;
    dataset.display = displays[(displays.indexOf(dataset.display) + 1) % displays.length];
  };
  const keys = { KeyW: 'go', ArrowUp: 'go', KeyS: 'brake', ArrowDown: 'brake', KeyX: 'reverse' };

  addEventListener('keydown', event => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (keys[event.code]) { event.preventDefault(); press(keys[event.code], event.code, true); return; }
    if (event.repeat) return;
    if (event.code === 'KeyV') lookAhead();
    else if (event.code === 'KeyZ') cycleZoom();
    else if (event.code === 'KeyM') toggleMap();
    else if (event.code === 'KeyH') cycleDisplay();
    else if (event.code === 'KeyT') togglePicker();
    else if (event.code === 'KeyR') { park(0); lookAhead(); }
    else if (event.code === 'KeyN') jumpStation(1);
    else if (event.code === 'KeyP') jumpStation(-1);
    else if (event.code === 'KeyF') effects.toggle();
    else if (event.code === 'KeyC') { if (car) car.group.visible = !car.group.visible; }
    else if (event.code === 'KeyO') sounds.toggle();
    else if (event.code === 'KeyL') tram.looping = !tram.looping;
    else if (event.code === 'Escape') { $('help').hidden = picker.hidden = true; relock = false; }
  });
  addEventListener('keyup', event => { if (keys[event.code]) press(keys[event.code], event.code, false); });
  addEventListener('blur', releaseAll);
  document.addEventListener('visibilitychange', releaseAll);
  addEventListener('contextmenu', event => event.preventDefault());

  for (const action of ['go', 'brake', 'reverse']) {
    const button = $(`btn-${action}`);
    button.addEventListener('pointerdown', event => { button.setPointerCapture(event.pointerId); press(action, 'pointer', true); });
    for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) button.addEventListener(type, () => press(action, 'pointer', false));
    button.addEventListener('keydown', event => { if (event.code === 'Space' || event.code === 'Enter') press(action, 'button', true); });
    button.addEventListener('keyup', () => press(action, 'button', false));
  }
  $('btn-front').addEventListener('click', lookAhead);
  $('btn-zoom').addEventListener('click', cycleZoom);
  $('btn-prev').hidden = $('btn-next').hidden = !stations.length;
  $('btn-prev').addEventListener('click', () => jumpStation(-1));
  $('btn-next').addEventListener('click', () => jumpStation(1));
  $('btn-pick').hidden = !picker.childElementCount;
  $('btn-pick').addEventListener('click', togglePicker);
  $('btn-map').addEventListener('click', toggleMap);
  $('btn-hide').addEventListener('click', cycleDisplay);
  $('btn-fx').addEventListener('click', () => effects.toggle());
  $('btn-sound').addEventListener('click', () => sounds.toggle());
  $('btn-help').addEventListener('click', () => { $('help').hidden = !$('help').hidden; });
  $('btn-start').addEventListener('click', event => {
    $('help').hidden = true;
    if (event.pointerType !== 'touch' && matchMedia('(pointer: fine)').matches) lockMouse();
  });

  // 滑鼠:點一下鎖定,移動即可轉頭,Esc 解除;觸控,或瀏覽器不允許鎖定時,改用拖曳
  const canvas = $('view');
  let pointer = null, lastX = 0, lastY = 0, startX = 0, startY = 0, tapping = false;
  const isLocked = () => document.pointerLockElement === canvas;
  const endDrag = () => { pointer = null; canvas.classList.remove('dragging'); };
  const lockMouse = async () => {
    try { await canvas.requestPointerLock(); } catch { /* 剛按 Esc 後短時間內會被拒絕,此時仍可拖曳 */ }
  };
  const look = (yaw, pitch) => {
    view.yaw += yaw / view.zoom; // 望遠時轉頭等比放慢,才好對準
    view.pitch = clamp(view.pitch + pitch / view.zoom, -1.5, 1.5);
  };
  document.addEventListener('pointerlockchange', () => {
    endDrag();
    $('lock-hint').hidden = !isLocked();
    if (isLocked()) picker.hidden = true;
  });
  document.addEventListener('mousemove', event => {
    if (isLocked()) look(-event.movementX * LOCKED_SENSITIVITY, -event.movementY * LOCKED_SENSITIVITY);
  });
  canvas.addEventListener('pointerdown', event => {
    if (pointer !== null || isLocked()) return;
    pointer = event.pointerId; lastX = startX = event.clientX; lastY = startY = event.clientY;
    tapping = event.pointerType !== 'mouse';
    canvas.setPointerCapture(pointer); canvas.classList.add('dragging');
    if (event.pointerType === 'mouse' && event.button === 0) lockMouse();
  });
  canvas.addEventListener('pointermove', event => {
    if (event.pointerId !== pointer || isLocked()) return;
    if (Math.hypot(event.clientX - startX, event.clientY - startY) > 10) tapping = false;
    // 抓著景物拖動:往右拖,視線轉向左
    const perPixel = Math.PI / 2 / Math.max(400, Math.min(innerWidth, innerHeight));
    look((event.clientX - lastX) * perPixel, (event.clientY - lastY) * perPixel);
    lastX = event.clientX; lastY = event.clientY;
  });
  for (const type of ['pointerup', 'pointercancel']) canvas.addEventListener(type, event => {
    if (event.pointerId !== pointer) return;
    endDrag();
    // 按鈕隱藏後,觸控裝置點一下畫面切到下一段,才回得來
    if (tapping && type === 'pointerup' && document.body.dataset.display !== 'all') cycleDisplay();
  });
  canvas.addEventListener('wheel', event => {
    event.preventDefault();
    tram.speed = clamp(tram.speed - Math.sign(event.deltaY) * 0.5, -TRAM.max, TRAM.max);
  }, { passive: false });
  return input;
}
