"use client";

import React, { useEffect, useRef } from "react";
import { PlayCircle } from "lucide-react";
import { api } from "@/lib/api";
import type { VideoDetail } from "@/lib/types";

export function VideoPlayer({
  video,
  seekSeconds,
  seekTrigger,
}: {
  video: VideoDetail;
  seekSeconds: number | null;
  seekTrigger: number;
}) {
  const iframeRef = useRef<HTMLIFrameElement | null>(null);
  const mediaRef = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    if (seekSeconds === null || seekSeconds < 0) return;

    if (video.youtube_video_id && iframeRef.current?.contentWindow) {
      iframeRef.current.contentWindow.postMessage(
        JSON.stringify({
          event: "command",
          func: "seekTo",
          args: [seekSeconds, true],
        }),
        "*"
      );
      iframeRef.current.contentWindow.postMessage(
        JSON.stringify({
          event: "command",
          func: "playVideo",
          args: [],
        }),
        "*"
      );
    }

    if (mediaRef.current) {
      mediaRef.current.currentTime = seekSeconds;
      mediaRef.current.play().catch(() => undefined);
    }
  }, [seekSeconds, seekTrigger, video.youtube_video_id]);

  if (video.youtube_video_id) {
    return (
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-black dark:border-slate-800">
        <div className="aspect-video w-full">
          <iframe
            ref={iframeRef}
            title={video.title}
            src={`https://www.youtube.com/embed/${video.youtube_video_id}?enablejsapi=1&rel=0`}
            className="h-full w-full"
            allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
            allowFullScreen
          />
        </div>
      </div>
    );
  }

  if (video.source_type === "upload") {
    return (
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-black dark:border-slate-800">
        <video
          ref={mediaRef}
          controls
          className="aspect-video w-full"
          src={api.getStreamSourceUrl(video.id)}
        />
      </div>
    );
  }

  return (
    <div className="flex items-center justify-center rounded-2xl border border-dashed border-slate-300 p-6 text-xs text-slate-500 dark:border-slate-800">
      <PlayCircle className="mr-2 h-4 w-4" />
      Embedded player unavailable for this source.
    </div>
  );
}
