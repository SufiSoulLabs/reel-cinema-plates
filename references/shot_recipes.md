# Reel Cinema Plates (`v4.4`) — Living Brushstroke Shot Recipes & Craft Rules

Core craft rules for **1080×1920 @ 30fps CFR BT.709** living-painting hero shots (`look="noir_painted"`).

## 1. Non-Negotiable Craft Rules
1. **Painted, Never Photographed:** Matte opaque gouache with touches of dry oil on rough woven linen; visible flat hog-bristle strokes and dry-brush scumbling; severely muted Prussian-slate, charcoal, raw-umber, and tarnished-ochre palette (quiet Edward Hopper nocturnal chiaroscuro solitude — **never** studio animation, **never** glossy/plastic CG, **never** photographic). Strictly **no hands, no cute props**.
2. **Approve Lit Clay + Painted Keyframes + Projection Mask Before GPU:** Always render overscan lit clay stills (`render_overscan_clay()`), generate cascaded painted keyframes (`render_projected_guide()`), and inspect `vace_rgb` + `vace_mask` (`mean_mask_frac < 0.10` target) before calling `cinema_worker.py`.
3. **1-to-1 Spatial Alignment Rule for Portal Match-Cuts (`vace_matchcut`):** Never bridge two frames whose hero landmarks are mirrored or rotated 180° apart. Paint a misty preview of World B *inside* an antique gilded mirror (`ornate_mirror_01`), window, or picture frame on Act I's last frame (`f49`), align Act II's Frame 1 (`1.0×` cropped), and bridge across `21–33` frames -> `41–44` S-curve eased frames with `reference_images=[img_a, img_b]`.
4. **Never Burn `720p` GPU on Small Framed Plates:** Keep editorial inset plates at `role="framed_plate"` (`480×832`, `~$0.03` on `i2v_a14b`) and reserve `role="hero_full"` (`720×1280` native -> antialias bicubic `1080×1920`) for full-bleed hero shots.
5. **Instagram Reels Safe-Zone Discipline:** Keep all titles, framed plates, and captions strictly inside `x in [68, 884]`, `y in [276, 1365]`, reserving `y in [1292, 1358]` for quiet editorial subtitles when captions are enabled.

## 2. True 3D Multi-Camera Painting Projection (`mode="vace_3d_project"`)
1. **3-Plane Dressed Noir Tableaux (`show_pedestal=False`):** Never leave a single prop on a bare geometric pedestal cube. Compose all three depth planes with GLTF-verified `CC0-1.0` Poly Haven photogrammetry assets (`scripts/polyhaven_cache.py`, auto `1k->2k->4k` fallback):
   - **Plane 1 (Foreground lens-edge silhouette for visceral 3D parallax):** `Chandelier_01` (`physics="sway_pendulum"`), `street_lamp_01`, `fancy_picture_frame_01`.
   - **Plane 2 (Inhabited hero tableau):** `wooden_table_02`, `round_wooden_table_01`, `ornate_mirror_01`, `brass_candleholders`, `book_encyclopedia_set_01`, `wine_bottles_01`, `Lantern_01`, `vintage_suitcase`, `GreenChair_01`, `wooden_bookshelf_worn`, `vintage_grandfather_clock_01`, `wine_barrel_01`.
   - **Plane 3 (Deep horizon vista):** Pass `backdrop_image` (16:9 gouache-on-linen sea/storm/skyline painting) to wrap an 18m seamless `BackdropVista` dome behind open terraces or windows with **`0%` sky disocclusion mask** and real 3D parallax.
2. **Non-Linear Camera Velocity (`camera_ease`):** Replace flat linear splines with `breach_settle` (fast doorway breach decelerating into hushed arrival), `slow_surge` (ominous creep accelerating into a portal dive), or `pendulum_breath` (velvet S-curve for arcs & orbits).
3. **Analytical Keyframe Coverage (`plan_projection_keyframes()`):** Call `plan_projection_keyframes(spec, num_frames=49)` (`<1ms` CPU) to place minimal 1-based keyframes accounting for non-linear `camera_ease` and wide orbits so `mean_mask_frac` stays `<8%` (`>92%` pixel-locked).
4. **`1.15×` Pro VFX Overscan + Cascaded Project-Then-Paint (`render_overscan_clay` + `render_projected_guide`):** Paint Frame 1 at `lens / 1.15` (`keyframe_overscans={1: 1.15}`), project it onto planned mid/end frames, and paint over the projected guides so pigments, wood planks, and lighting never pop across angles.
5. **Sticky Object-Space Projection for Openers & Kinetic Props:** Animated openers (`swinging_doors`, `dilating_iris`, `spinning_gears`, `split_monolith`) and moving props (`sway_pendulum`, `float_drift`, `rigidbody_freeze`) automatically bind per-keyframe `StickyProj_*` object-space projection with zero texture sliding.
6. **EXR Silhouette Bleed Guard + Soft Feathered VACE Masks (`bleed_guard_px=5`, `feather_mask_px=2.5`) + 3D `LivingMask`:** Masks only the true 1-px depth-jump fringe behind foreground silhouettes, feathers mask boundaries, and ORs depth-occluded 3D `living_zones` (`flame_core`, `rain_pane`, `smoke_plume`, `dust_beam`) so only flames/rain/smoke animate while solid surfaces stay locked in real brushwork.
7. **Pure-Blender `$0.00`-GPU Fast Path:** When `mean_mask_frac < 0.05` on gentle parallax plates, pass `pure_blender_out` to `render_projected_painting()` to export a finished `1080×1920 @ 30fps CFR BT.709` living painting at `$0.00` Modal GPU.

## 3. Single-Painting 3D Moves & Framed B-Roll (`vace_3d_photo` & `i2v_a14b`)
- **`vace_3d_photo` (`scripts/photo_3d_cam.py`):** For non-Blender worlds (ocean storms, misty boulevards, alpine ridges), lift a single gouache painting via Apache-2.0 `Depth-Anything-V2-Small` ONNX across `5` camera curves (`dolly_push_3d`, `parallax_orbit_35`, `vertigo_warp_3d`, `crane_plunge_3d`, `whip_surge_3d`) with silhouette discontinuity filtering (`|∇Z|/Z < 0.085`).
- **`i2v_a14b` (`role="framed_plate"`, `~$0.03/shot`):** Fast 480p painted B-roll (`Wan2.2-I2V-A14B` + `LightX2V` 4-step + `PainterI2V` `motion_amplitude=1.15` + `MIT NAG` `3.5`) for editorial inset apertures when a full 3D Blender set isn't needed.

## 4. Automatic `$0.00` Living Brushstroke Finish, Transitions & Audio
- **`apply_painted_canvas_finish()` (`scripts/cinema_optics.py`, auto-run by `cinema_worker.py`):**
  1. **50× Fast Vectorized Despeckle** (`_despeckle_bright_outliers`) removes dark-shadow VACE lint.
  2. **Cody Gindy Faceted Brushstroke Normals (`facet_normals=True`)** flattens 16-bit Blender normals into anisotropic brush planes so moving light hits individual gouache strokes.
  3. **Signed Light-Event Sweeps (`light_event`: `passing_lantern`, `lighthouse_sweep`, `storm_flash`, `venetian_drift`, `hearth_breath`)** sweep signed `+warm ochre / -cool Prussian` chiaroscuro across faceted normals.
  4. **16-Bit Depth-Silhouette Edge Breakup (`edge_breakup=0.26`)** breaks CAD-straight 3D mesh edges with subtle `±1.5px` bristle warp + whispering raw-umber dry-brush marks (zero cartoon outlines).
  5. **Split Cadence (`step_cadence=2` = `15fps` on-twos boil inside `30fps` 3D camera) + 3-Band Depth-Occluded Atmosphere (`dust_motes` / `rain_streaks`) + Belgian Linen Tooth.**
- **Transitions, 3D Titles & Soundstage:** Join painted cuts with `apply_charcoal_wash_transition()`, keep `bokeh_radius=0.0` on `render_video_depth_title()`, and use silent delivery, host narration, local `CC0` SFX, or `MIT ACE-Step-1.5` (`-14.0 LUFS`, two-pass `loudnorm`).
