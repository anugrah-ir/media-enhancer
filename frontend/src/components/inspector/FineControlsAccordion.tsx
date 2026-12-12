"use client";

import React from "react";
import { AccordionSection, SliderRow, SwitchRow } from "@/components/ui/StudioPrimitives";
import { DEFAULT_PIPELINE_CONFIG } from "@/lib/presets";
import { useStudioStore } from "@/store/useStudioStore";
import type { DenoiseAlgorithm, SuperResModel } from "@/types/pipeline";

export function FineControlsAccordion() {
  const config = useStudioStore((s) => s.config);
  const activeMedia = useStudioStore((s) => s.activeMedia);
  const setConfig = useStudioStore((s) => s.setConfig);

  const isAiActive = config.method === "hybrid" || config.method === "ai";
  const isVideo = activeMedia?.media_type === "video";

  return (
    <div className="divide-y divide-zinc-800/80">
      <AccordionSection title="Restoration & Denoise" defaultOpen>
        <SliderRow
          label="Denoise Strength"
          value={config.restoration.denoise_strength}
          min={0}
          max={1}
          step={0.05}
          defaultValue={DEFAULT_PIPELINE_CONFIG.restoration.denoise_strength}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              restoration: { ...p.restoration, denoise_strength: v },
            }))
          }
        />

        <div className="space-y-1">
          <label className="text-xs text-zinc-300">Denoise Algorithm</label>
          <select
            value={config.restoration.denoise_algorithm}
            onChange={(e) =>
              setConfig((p) => ({
                ...p,
                level: "custom",
                restoration: {
                  ...p.restoration,
                  denoise_algorithm: e.target.value as DenoiseAlgorithm,
                },
              }))
            }
            className="w-full rounded-md border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs text-zinc-200 outline-none focus:border-blue-500"
          >
            <option value="bilateral">Bilateral (Fast, Edge-Preserving)</option>
            <option value="nlm">Non-Local Means (Stronger Cleanup)</option>
            <option value="ai">AI Guided</option>
          </select>
        </div>

        <SliderRow
          label="Compression Deblock"
          value={config.restoration.deblock}
          min={0}
          max={1}
          step={0.05}
          defaultValue={DEFAULT_PIPELINE_CONFIG.restoration.deblock}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              restoration: { ...p.restoration, deblock: v },
            }))
          }
        />

        <SwitchRow
          label="Chromatic Aberration Fix"
          description="Align radial R/B color fringes"
          checked={config.restoration.chromatic_aberration_fix}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              restoration: { ...p.restoration, chromatic_aberration_fix: v },
            }))
          }
        />
      </AccordionSection>

      {isAiActive && (
        <AccordionSection title="AI Reconstruction" defaultOpen badge={config.method.toUpperCase()}>
          <div className="space-y-1">
            <label className="text-xs text-zinc-300">Super-Resolution Scale</label>
            <select
              value={config.ai.super_res_model}
              onChange={(e) => {
                const model = e.target.value as SuperResModel;
                const factor = model === "realesrgan_x4" ? 4 : model === "realesrgan_x2" ? 2 : 1;
                setConfig((p) => ({
                  ...p,
                  level: "custom",
                  ai: { ...p.ai, super_res_model: model, upscale_factor: factor },
                }));
              }}
              className="w-full rounded-md border border-zinc-800 bg-zinc-900 px-2.5 py-1.5 text-xs text-zinc-200 outline-none focus:border-blue-500"
            >
              <option value="none">1x Restore Detail Only</option>
              <option value="realesrgan_x2">2x Real-ESRGAN Upscale</option>
              <option value="realesrgan_x4">4x Real-ESRGAN Super-Res</option>
            </select>
          </div>

          <SwitchRow
            label="AI Face Restoration"
            description="Restore facial details (GFPGAN)"
            checked={config.ai.face_enhance}
            onChange={(v) =>
              setConfig((p) => ({
                ...p,
                level: "custom",
                ai: { ...p.ai, face_enhance: v },
              }))
            }
          />

          {config.ai.face_enhance && (
            <SliderRow
              label="Face Identity Fidelity"
              value={config.ai.face_fidelity}
              min={0}
              max={1}
              step={0.05}
              defaultValue={0.7}
              onChange={(v) =>
                setConfig((p) => ({
                  ...p,
                  level: "custom",
                  ai: { ...p.ai, face_fidelity: v },
                }))
              }
            />
          )}

          <SliderRow
            label="AI Blend Opacity"
            value={config.ai.blend_opacity}
            min={0}
            max={1}
            step={0.05}
            defaultValue={0.85}
            onChange={(v) =>
              setConfig((p) => ({
                ...p,
                level: "custom",
                ai: { ...p.ai, blend_opacity: v },
              }))
            }
          />
        </AccordionSection>
      )}

      <AccordionSection title="Tone & Color Grading" defaultOpen>
        <SwitchRow
          label="Auto White Balance"
          description="Shades-of-Gray illuminant correction"
          checked={config.color.auto_white_balance}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              color: { ...p.color, auto_white_balance: v },
            }))
          }
        />

        <SliderRow
          label="Dynamic Range (CLAHE)"
          value={config.color.clahe_clip_limit}
          min={0}
          max={4.5}
          step={0.1}
          defaultValue={DEFAULT_PIPELINE_CONFIG.color.clahe_clip_limit}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              color: { ...p.color, clahe_clip_limit: v },
            }))
          }
        />

        <SliderRow
          label="Exposure (EV)"
          value={config.color.exposure}
          min={-1.5}
          max={1.5}
          step={0.05}
          defaultValue={0}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              color: { ...p.color, exposure: v },
            }))
          }
        />

        <SliderRow
          label="Contrast"
          value={config.color.contrast}
          min={-0.6}
          max={0.8}
          step={0.05}
          defaultValue={DEFAULT_PIPELINE_CONFIG.color.contrast}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              color: { ...p.color, contrast: v },
            }))
          }
        />

        <SliderRow
          label="Highlights"
          value={config.color.highlights}
          min={-0.8}
          max={0.8}
          step={0.05}
          defaultValue={DEFAULT_PIPELINE_CONFIG.color.highlights}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              color: { ...p.color, highlights: v },
            }))
          }
        />

        <SliderRow
          label="Shadows"
          value={config.color.shadows}
          min={-0.8}
          max={0.8}
          step={0.05}
          defaultValue={DEFAULT_PIPELINE_CONFIG.color.shadows}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              color: { ...p.color, shadows: v },
            }))
          }
        />

        <SliderRow
          label="Saturation"
          value={config.color.saturation}
          min={-0.8}
          max={0.8}
          step={0.04}
          defaultValue={DEFAULT_PIPELINE_CONFIG.color.saturation}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              color: { ...p.color, saturation: v },
            }))
          }
        />

        <SliderRow
          label="Vibrance"
          value={config.color.vibrance}
          min={-0.8}
          max={0.8}
          step={0.04}
          defaultValue={DEFAULT_PIPELINE_CONFIG.color.vibrance}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              color: { ...p.color, vibrance: v },
            }))
          }
        />
      </AccordionSection>

      <AccordionSection title="Sharpness & Sensor Grain">
        <SliderRow
          label="Unsharp Mask Amount"
          value={config.detail.sharpen_amount}
          min={0}
          max={1.5}
          step={0.05}
          defaultValue={DEFAULT_PIPELINE_CONFIG.detail.sharpen_amount}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              detail: { ...p.detail, sharpen_amount: v },
            }))
          }
        />
        <SliderRow
          label="Sharpen Radius"
          value={config.detail.sharpen_radius}
          min={0.4}
          max={3.0}
          step={0.1}
          defaultValue={DEFAULT_PIPELINE_CONFIG.detail.sharpen_radius}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              detail: { ...p.detail, sharpen_radius: v },
            }))
          }
        />
        <SliderRow
          label="Modern Sensor Grain"
          value={config.detail.grain_amount}
          min={0}
          max={0.5}
          step={0.02}
          defaultValue={0}
          onChange={(v) =>
            setConfig((p) => ({
              ...p,
              level: "custom",
              detail: { ...p.detail, grain_amount: v },
            }))
          }
        />
      </AccordionSection>

      {isVideo && (
        <AccordionSection title="Video Processing" defaultOpen badge="VIDEO">
          <SwitchRow
            label="Video Stabilization"
            description="2-pass VidStab motion smoothing"
            checked={config.video.stabilize}
            onChange={(v) =>
              setConfig((p) => ({
                ...p,
                video: { ...p.video, stabilize: v },
              }))
            }
          />
          <SwitchRow
            label="Neural Frame Interpolation"
            description="Synthesize smooth 60fps frames"
            checked={config.video.frame_interpolation}
            onChange={(v) =>
              setConfig((p) => ({
                ...p,
                video: {
                  ...p.video,
                  frame_interpolation: v,
                  target_fps: v ? 60 : null,
                },
              }))
            }
          />
        </AccordionSection>
      )}
    </div>
  );
}
