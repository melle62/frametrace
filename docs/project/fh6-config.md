# Forza Horizon 6: settings file (for a Frametrace settings reader)

From Melvin's PC, 2026-11-27, Steam build 26422872 (exe 6.483.970.0). The file has no account
names, IDs or paths (`HardwareHash="0"`). Checked line by line against his five menu
screenshots from the same day: every menu value matches.

## Where and what

- **Path (Steam):** `%LOCALAPPDATA%\ForzaHorizon6\LocalStorage_Shared\ForzaUserConfigSelections\UserConfigSelections`
  (no extension; PCGamingWiki and a Steam guide give the same path). The folder name is the exe
  stem (`forzahorizon6`) in different letter case. Xbox app / Microsoft Store path: unknown
  (the Research Bot is looking, 2026-11-30: unverified). A reader that only looks under
  `%LOCALAPPDATA%\ForzaHorizon6` would miss Store installs, so it must say "not found" there,
  never "no settings".
- **Format:** XML, `<UserConfig Version="52">` with two parts:
  - `<selections>`: one `<option id="…" value="N"/>` per menu setting. N looks like the position
    in the menu's option list (0 = Off or the lowest). These are the menu choices.
  - `<settings>`: what the choices expand to (cubemap sizes, mirror resolution, LOD ranges,
    `isDynamic` / `dynamicValue` pairs), plus resolution, full screen, FOVs, sharpness and UI
    scale, which are only stored here.
- The preset ("High+RT") isn't stored; it's derived from the choices.
- **Reader idea (per engine, ForzaTech):** parse `<selections>` with `xml.etree`, report
  `option id = value`, add `ResolutionWidth`/`ResolutionHeight`/`Fullscreen` and the sharpness
  values from `<settings>`. Locate the file under `%LOCALAPPDATA%\<dir>\LocalStorage_Shared\ForzaUserConfigSelections\`
  where `<dir>` matches the exe stem case-insensitively, so FH5 and Forza Motorsport would work
  the same way if their layout matches (unverified). Stdlib only, no game list.
- **Why it matters:** `quality.py` only accepts a pair when both captures' settings were read.
  Until this reader exists, no FH6 run can count toward trusted data or measured costs.

## Selections → menu (2026-11-27)

| Menu (group) | Option id | Value | Menu showed |
|---|---|---|---|
| Frame Rate | FrameRate | 3 | 280 FPS |
| Vertical Synchronization | VSync | 0 | Off |
| HDR | EnableHDR | 0 | No HDR Display Detected |
| Motion Blur | MotionBlurAmount | 1 | Short |
| Show FPS | ShowFPS | 0 | Off |
| Resolution Scaling (group) | ResolutionScaling | 0 | FSR 3.1.5, XeSS-SR, CAS all Off |
| AMD FSR 3.1.5 | FSR3Mode | 0 | Off |
| Intel XeSS-SR | XeSSMode | 0 | Off |
| NVIDIA DLSS | NVIDIATech | 1 | On |
| Super Resolution | DLSSMode | 0 | Off |
| Frame Generation | DLSSGMode | 0 | Off |
| NVIDIA Reflex Low Latency | REFLEXMode | 1 | On |
| TAA | TAA | 0 | Off |
| NVIDIA DLAA | DLAA | 0 | Off |
| AMD FSR 3.1.5 AA | FSR3AA | 1 | On |
| Intel XeSS AA | XeSSAA | 0 | Off |
| Car Level of Detail | CarLOD | 2 | High |
| Environment Texture Quality | EnvStreamingTex | 2 | High |
| Environment Geometry Quality | GeometryQuality | 3 | High |
| Car Reflection Quality | ReflectionQuality | 3 | High |
| Screen Space Reflections Quality | SSRQuality | 0 | Off |
| Raytraced Reflections Quality | RTReflectionQuality | 1 | Low |
| Shadow Quality | ShadowQuality | 2 | High (guides list Off, Low, High, Ultra, Extreme) |
| Night Shadows | NightShadows | 0 | Off |
| Screen Space GI Quality | SSGIQuality | 0 | Off |
| Raytraced GI Quality | RTGIQuality | 1 | Low |
| Shader Quality | ShaderQuality | 2 | High |
| Audio Quality | AudioQuality | 3 | High |
| Deformable Terrain Quality | DeformableSnowQuality | 2 | High |
| Particle Effects Quality | ParticlesSettings | 2 | Medium |
| Volumetric Fog Quality | VolumetricFogQuality | 3 | High |
| Lens Effects | LensEffects | 3 | High |
| Motion Blur Quality | MotionBlurQuality | 2 | High |
| (not in the screenshots) | UseDynamicOptimization | 0 | unknown |

Only in `<settings>`: `ResolutionWidth` 2560, `ResolutionHeight` 1440, `Fullscreen` 1 (Full
Screen On), `UIScale` 1.0 (User Interface Scale 100), `FSR3AASharpness` 0.1 (the menu's
Sharpness 0.1), FOVs `FollowLowFOV` 48.5 (Chase, menu shows 49), `FollowHighFOV` 58 (Far Chase),
`DriverFOV` 48, `DriverNoWheelFOV` 48 (Dashboard), `HoodFOV` 66, `BumperHighFOV` 58, plus
separate `DLC1…FOV` values.

## The file

```xml
<UserConfig Version="52" HardwareHash="0">
  <settings>
    <PresentInterval value="2"/>
    <MonitorRefreshPeriod value="0.003571"/>
    <CollidableShadows isDynamic="0" dynamicValue="Default" name="Default" value="1"/>
    <UIScale value="1.000000"/>
    <CarSpecularCubemapResolution isDynamic="1" dynamicValue="High"/>
    <GlobalSpecularCubemapResolution isDynamic="0" dynamicValue="Default" name="Default" value="512"/>
    <CarSpecularCubemapMSAA isDynamic="0" dynamicValue="Default" name="Default" value="0"/>
    <CubemapDrawDistanceScalar isDynamic="0" dynamicValue="Default" name="Default" value="3.000000"/>
    <CubemapMeshSizeThresholdScalar isDynamic="0" dynamicValue="Default" name="Default" value="0.143000"/>
    <ParticleRateScale isDynamic="0" dynamicValue="" name="Default" value="1.000000"/>
    <EnvMapFrequencyScale isDynamic="1" dynamicValue="High"/>
    <CarReflectionLOD isDynamic="1" dynamicValue="High"/>
    <TilingScenario isDynamic="0" dynamicValue="" name="Default" value="0"/>
    <CollidablesInMirror isDynamic="0" dynamicValue="Default" name="Default" value="0"/>
    <MaxCarsInMirror isDynamic="0" dynamicValue="Default" name="Default" value="7"/>
    <LOD3CarsInMirror isDynamic="0" dynamicValue="Default" name="Default" value="1"/>
    <HalfRateMirror isDynamic="0" dynamicValue="Default" name="Default" value="0"/>
    <ParticlesInMirror isDynamic="0" dynamicValue="Default" name="Default" value="0"/>
    <CarFocusLODMinMax isDynamic="1" dynamicValue="High"/>
    <CarNonFocusLODMinMax isDynamic="0" dynamicValue="Default" name="Default" min="1" max="5"/>
    <ShadowMapUpdateRateWhenReduced isDynamic="0" dynamicValue="" name="Default" value="1.000000"/>
    <AllowScreenTearing isDynamic="0" dynamicValue="Default" name="Default" value="1"/>
    <EnableWindshieldReflections isDynamic="0" dynamicValue="Default" name="Default" value="1"/>
    <WindshieldReflectionResolution isDynamic="0" dynamicValue="Default" name="Default" value="512"/>
    <MirrorResolution isDynamic="0" dynamicValue="Default" name="Default" value="320"/>
    <MirrorFarDistance isDynamic="0" dynamicValue="Default" name="Default" value="2000"/>
    <ResolutionWidth value="2560"/>
    <ResolutionHeight value="1440"/>
    <Fullscreen value="1"/>
    <ShowFPS isDynamic="0" dynamicValue="Default" name="Default" value="0"/>
    <UseDynamicOptimization value="1"/>
    <DeformableSnowQuality isDynamic="0" dynamicValue="" Active="1" TessellationLOD0Dist="12.000000" TessellationLOD0EdgeLength="0.250000" TessellationLOD1Dist="20.000000" TessellationLOD1EdgeLength="1.000000" TessellationLOD2Dist="35.000000" TessellationLOD2EdgeLength="2.000000" VertexModifyMinDist="20.000000" VertexModifyMaxDist="35.000000"/>
    <MasterVolume value="1.000000"/>
    <StreamerMode value="0"/>
    <ParticlesQuality isDynamic="0" dynamicValue="" name="Default" value="Medium"/>
    <UIHUDGlassCaptureEnabled isDynamic="0" dynamicValue="Default" name="Default" value="1"/>
    <MegaTextureLowSpeedBudget isDynamic="0" dynamicValue="" name="Default" value="0.025000"/>
    <MegaTextureHighSpeedBudget isDynamic="0" dynamicValue="" name="Default" value="0.003000"/>
    <FollowLowFOV value="48.500000"/>
    <FollowHighFOV value="58.000000"/>
    <DriverFOV value="48.000000"/>
    <DriverNoWheelFOV value="48.000000"/>
    <HoodFOV value="66.000000"/>
    <BumperHighFOV value="58.000000"/>
    <DepthPrePass isDynamic="0" dynamicValue="" TrackCullDistanceDefault="0.000000" TrackCullDistanceReduced="200.000000"/>
    <ScreenAreaTestsMain isDynamic="0" dynamicValue="Default" MainScene="200.000000" Depth="60.000000" Cinematic="130.000000" GroundReflection="23.000000"/>
    <ScreenAreaTestsShadow isDynamic="0" dynamicValue="Default" name="Default" value="100.000000"/>
    <ScreenAreaTestsCubemap isDynamic="0" dynamicValue="Default" name="Default" value="70.000000"/>
    <ScreenAreaTestsMirror isDynamic="0" dynamicValue="Default" name="Default" value="5.000000"/>
    <FWDPlusQuality isDynamic="1" dynamicValue="High"/>
    <KeepCarsClean isDynamic="0" dynamicValue="" name="Default" value="0"/>
    <EnablePCHDR isDynamic="0" dynamicValue="Default" name="Default" value="0"/>
    <UseLowQualityAIDrivers isDynamic="0" dynamicValue="Default" name="Default" value="0"/>
    <TAASharpness value="0.500000"/>
    <CASSharpness value="0.500000"/>
    <DLAASharpness value="0.200000"/>
    <DLSSSharpness value="0.500000"/>
    <XeSSSharpness value="0.500000"/>
    <XeSSAASharpness value="0.500000"/>
    <DLC1FollowLowFOV value="65.000000"/>
    <DLC1FollowHighFOV value="65.000000"/>
    <DLC1DriverFOV value="45.000000"/>
    <DLC1DriverNoWheelFOV value="45.000000"/>
    <DLC1HoodFOV value="53.000000"/>
    <DLC1BumperHighFOV value="53.000000"/>
    <FSR3Sharpness value="0.500000"/>
    <FSR3AASharpness value="0.100000"/>
  </settings>
  <selections>
    <option id="UseDynamicOptimization" value="0"/>
    <option id="FrameRate" value="3"/>
    <option id="VSync" value="0"/>
    <option id="EnableHDR" value="0"/>
    <option id="MotionBlurAmount" value="1"/>
    <option id="ShowFPS" value="0"/>
    <option id="ResolutionScaling" value="0"/>
    <option id="DLSSMode" value="0"/>
    <option id="DLSSGMode" value="0"/>
    <option id="FSR3Mode" value="0"/>
    <option id="XeSSMode" value="0"/>
    <option id="REFLEXMode" value="1"/>
    <option id="NVIDIATech" value="1"/>
    <option id="CarLOD" value="2"/>
    <option id="EnvStreamingTex" value="2"/>
    <option id="GeometryQuality" value="3"/>
    <option id="ReflectionQuality" value="3"/>
    <option id="SSRQuality" value="0"/>
    <option id="RTReflectionQuality" value="1"/>
    <option id="ShadowQuality" value="2"/>
    <option id="NightShadows" value="0"/>
    <option id="SSGIQuality" value="0"/>
    <option id="RTGIQuality" value="1"/>
    <option id="ShaderQuality" value="2"/>
    <option id="AudioQuality" value="3"/>
    <option id="DeformableSnowQuality" value="2"/>
    <option id="ParticlesSettings" value="2"/>
    <option id="VolumetricFogQuality" value="3"/>
    <option id="LensEffects" value="3"/>
    <option id="MotionBlurQuality" value="2"/>
    <option id="TAA" value="0"/>
    <option id="DLAA" value="0"/>
    <option id="FSR3AA" value="1"/>
    <option id="XeSSAA" value="0"/>
  </selections>
</UserConfig>
```
