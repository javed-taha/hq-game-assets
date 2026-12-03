"""Turn one photographed sky (an HDRI from Poly Haven, CC0) into what the game needs for daylight.

Writes into sky/:
  <id>_sky_4k.webp     the sky as an ordinary picture, 4096 x 2048, equirectangular, for the background
  <id>_env_512.hdr     a small full-brightness copy (Radiance .hdr, 512 x 256) with the sun's disc clamped, for soft light and reflections.
                       The sun itself is meant to be a separate directional light, so it is not counted twice.
  <id>_env_512.hdr.png the same file wrapped in a PNG by tools/pack_png.py (run that afterwards)
  sky.json             where the sun is, and the colours and strengths measured from the photograph

Directions use the three.js convention for an equirectangular picture that has not been rotated: y is up, and a direction (x, y, z)
appears in the picture at u = atan2(z, x) / (2 pi) + 0.5, v = asin(y) / pi + 0.5, with v = 1 at the top row.

Usage: python3 tools/sky.py <id> <source 2k .hdr> <source tone-mapped .jpg> <Poly Haven asset id>     (run from the top of the repository)
"""
import sys, json, math
import numpy as np, cv2
from PIL import Image

sid, hdr_path, jpg_path, source_id = sys.argv[1:5]
Image.MAX_IMAGE_PIXELS = None
img = cv2.imread(hdr_path, cv2.IMREAD_UNCHANGED)[:, :, ::-1].astype(np.float64)      # RGB, linear
H, W = img.shape[:2]
v = 1 - (np.arange(H) + 0.5) / H; u = (np.arange(W) + 0.5) / W
lat = (v - 0.5) * math.pi; lon = (u - 0.5) * 2 * math.pi
LAT, LON = np.meshgrid(lat, lon, indexing="ij")
D = np.stack([np.cos(LAT) * np.cos(LON), np.sin(LAT), np.cos(LAT) * np.sin(LON)], -1)   # direction of every pixel
dw = (math.pi / H) * (2 * math.pi / W) * np.cos(LAT)                                 # solid angle of every pixel
lum = img @ np.array([0.2126, 0.7152, 0.0722])

# the sun: the brightest pixel, then everything within 3 degrees of it that is far brighter than the sky around it
peak = np.unravel_index(np.argmax(lum), lum.shape); sun_dir0 = D[peak]
near = (D @ sun_dir0) > math.cos(math.radians(3.0))
ring = ((D @ sun_dir0) > math.cos(math.radians(12))) & ~((D @ sun_dir0) > math.cos(math.radians(6)))
sky_near = np.median(lum[ring])
disc = near & (lum > 8 * sky_near)
wts = (lum * dw)[disc]; sun_dir = (D[disc] * wts[:, None]).sum(0); sun_dir /= np.linalg.norm(sun_dir)
sun_rgb = (img[disc] * dw[disc][:, None]).sum(0)                                     # irradiance on a surface facing the sun
elev = math.degrees(math.asin(sun_dir[1])); azim = math.degrees(math.atan2(sun_dir[2], sun_dir[0]))

up = LAT > 0
sky = up & ~near
sky_h = (img[sky] * (dw[sky] * np.sin(LAT[sky]))[:, None]).sum(0)                    # sky light landing on flat ground
sun_h = sun_rgb * math.sin(math.radians(elev))                                       # sun light landing on flat ground
zen = img[(LAT > math.radians(60))].mean(0)
hor = img[(LAT > math.radians(2)) & (LAT < math.radians(10)) & ~near & ((D @ sun_dir0) < 0.5)].mean(0)
gnd = (img[~up] * dw[~up][:, None]).sum(0) / dw[~up].sum()
Y = lambda c: float(c @ np.array([0.2126, 0.7152, 0.0722]))
norm = lambda c: [round(float(x), 3) for x in (c / c.max())]
srgb = lambda c: "#%02x%02x%02x" % tuple(int(255 * (12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055) + 0.5) for x in np.clip(c / c.max(), 0, 1))

# background picture
Image.open(jpg_path).convert("RGB").resize((4096, 2048), Image.LANCZOS).save(f"sky/{sid}_sky_4k.webp", "WEBP", quality=82, method=6)
# small env with the sun's disc clamped to the brightness of the sky beside it
env = img.copy(); cap = 3 * sky_near
scale = np.minimum(1, cap / np.maximum(lum, 1e-9)); env[near] *= scale[near][:, None]
small = cv2.resize(env.astype(np.float32), (512, 256), interpolation=cv2.INTER_AREA)
cv2.imwrite(f"sky/{sid}_env_512.hdr", small[:, :, ::-1])

entry = {
    "id": sid, "use": "clear, cold winter day with a low sun",
    "sky": f"sky/{sid}_sky_4k.webp", "sky_size": [4096, 2048],
    "env_hdr_png": f"sky/{sid}_env_512.hdr.png", "env_size": [512, 256],
    "env_note": "Radiance .hdr wrapped in a PNG. The sun's disc is clamped; add the sun as a directional light.",
    "sun_direction": [round(float(x), 4) for x in sun_dir], "sun_elevation_deg": round(elev, 1), "sun_azimuth_deg": round(azim, 1),
    "sun_color_linear": norm(sun_rgb), "sun_color_srgb": srgb(sun_rgb),
    "sky_color_linear": norm(sky_h), "sky_color_srgb": srgb(sky_h),
    "zenith_srgb": srgb(zen), "horizon_srgb": srgb(hor), "ground_srgb": srgb(gnd),
    "sun_to_sky_on_flat_ground": round(Y(sun_h) / Y(sky_h), 2),
    "sun_facing_to_sky_on_flat_ground": round(Y(sun_rgb) / Y(sky_h), 2),
    "direction_convention": "three.js equirectangular, picture not rotated: u = atan2(z, x)/(2 pi) + 0.5, v = asin(y)/pi + 0.5, y up",
    "source": "Poly Haven", "source_id": source_id, "licence": "CC0",
}
json.dump({"note": ("One photographed sky per entry. Show <id>_sky_4k as the background. Light the scene with a directional light from sun_direction "
                    "in sun_color, and a sky light in sky_color; sun_to_sky_on_flat_ground is how many times brighter the sun's light is than the "
                    "sky's on level ground, measured from the photograph. If the sky is turned about the y axis, turn sun_direction with it."),
           "sky": [entry]}, open("sky/sky.json", "w"), indent=1)
print(json.dumps(entry, indent=1))
