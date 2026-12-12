"use client";

import React, { useCallback, useRef, useState } from "react";
import { Film, ImagePlus, Loader2, UploadCloud } from "lucide-react";
import { uploadMedia } from "@/lib/api";
import { useStudioStore } from "@/store/useStudioStore";
import { cn } from "@/lib/utils";

interface MediaDropzoneProps {
  compact?: boolean;
  onError?: (msg: string) => void;
}

export function MediaDropzone({ compact = false, onError }: MediaDropzoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const setActiveMedia = useStudioStore((s) => s.setActiveMedia);
  const addMediaToLibrary = useStudioStore((s) => s.addMediaToLibrary);

  const handleFiles = useCallback(
    async (files: FileList | null) => {
      if (!files || files.length === 0) return;
      setUploading(true);
      try {
        for (let i = 0; i < files.length; i++) {
          const res = await uploadMedia(files[i]);
          addMediaToLibrary(res.media);
          if (i === 0) {
            setActiveMedia(res.media);
          }
        }
      } catch (err) {
        onError?.(err instanceof Error ? err.message : "Upload failed");
      } finally {
        setUploading(false);
      }
    },
    [addMediaToLibrary, onError, setActiveMedia]
  );

  if (compact) {
    return (
      <>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".jpg,.jpeg,.png,.webp,.tif,.tiff,.mp4,.mov,.avi,.mkv"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        <button
          type="button"
          disabled={uploading}
          onClick={() => inputRef.current?.click()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-800/80 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-700 disabled:opacity-50"
        >
          {uploading ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
          ) : (
            <ImagePlus className="h-3.5 w-3.5" />
          )}
          Upload Media
        </button>
      </>
    );
  }

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        handleFiles(e.dataTransfer.files);
      }}
      onClick={() => inputRef.current?.click()}
      className={cn(
        "flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-12 text-center cursor-pointer transition-all max-w-xl w-full",
        dragging
          ? "border-blue-500 bg-blue-500/10"
          : "border-zinc-700/80 bg-[#16161a]/90 hover:border-zinc-500 hover:bg-[#1b1b21]"
      )}
    >
      <input
        ref={inputRef}
        type="file"
        multiple
        accept=".jpg,.jpeg,.png,.webp,.tif,.tiff,.mp4,.mov,.avi,.mkv"
        className="hidden"
        onChange={(e) => handleFiles(e.target.files)}
      />
      <div className="mb-4 rounded-full bg-zinc-800/90 p-4 text-blue-400">
        {uploading ? (
          <Loader2 className="h-8 w-8 animate-spin" />
        ) : (
          <UploadCloud className="h-8 w-8" />
        )}
      </div>
      <h3 className="text-base font-semibold text-zinc-100">
        {uploading ? "Analyzing & Generating Proxy..." : "Drop vintage photos or videos here"}
      </h3>
      <p className="mt-1.5 text-xs text-zinc-400 max-w-sm">
        Supports JPG, PNG, WEBP, TIFF photos and MP4, MOV, AVI, MKV camcorder footage.
        EXIF orientation and interlaced fields are normalized automatically.
      </p>
      <div className="mt-5 flex items-center gap-4 text-[11px] text-zinc-500">
        <span className="inline-flex items-center gap-1">
          <ImagePlus className="h-3.5 w-3.5" /> Up to 24MP+ Photos
        </span>
        <span className="inline-flex items-center gap-1">
          <Film className="h-3.5 w-3.5" /> Legacy Video & Audio
        </span>
      </div>
    </div>
  );
}
