import React, { useEffect, useRef } from 'react';
import { AudioVisualizerProps } from '../../types/audio';

export const AudioVisualizer: React.FC<AudioVisualizerProps> = ({
  analyserNode,
  isRecording,
  barCount = 28,
  height = 72,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const animFrameIdRef = useRef<number | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    // Handle high DPI displays (AMOLED/Retina)
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    const width = rect.width || 320;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    ctx.scale(dpr, dpr);

    if (!analyserNode || !isRecording) {
      // Clear canvas when idle
      ctx.clearRect(0, 0, width, height);
      // Draw quiet baseline dots
      const spacing = width / barCount;
      const barWidth = Math.max(3, spacing * 0.55);
      ctx.fillStyle = '#cbd5e1'; // light slate
      for (let i = 0; i < barCount; i++) {
        const x = i * spacing + (spacing - barWidth) / 2;
        const y = height / 2 - 1.5;
        ctx.beginPath();
        ctx.roundRect(x, y, barWidth, 3, 2);
        ctx.fill();
      }
      return;
    }

    const bufferLength = analyserNode.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);

    const render = () => {
      analyserNode.getByteFrequencyData(dataArray);

      ctx.clearRect(0, 0, width, height);

      const spacing = width / barCount;
      const barWidth = Math.max(3, spacing * 0.55);
      const step = Math.floor(bufferLength / barCount) || 1;

      for (let i = 0; i < barCount; i++) {
        const dataIdx = Math.min(i * step, bufferLength - 1);
        const value = dataArray[dataIdx] || 0;

        // Normalize (0 to 1) and scale to height
        const normalized = value / 255;
        const barHeight = Math.max(4, normalized * (height - 8));

        const x = i * spacing + (spacing - barWidth) / 2;
        const y = (height - barHeight) / 2; // Vertically centered

        // Agricultural gradient: Emerald -> Golden Mustard -> Warm Amber
        const grad = ctx.createLinearGradient(0, y + barHeight, 0, y);
        grad.addColorStop(0, '#10b981'); // Emerald
        grad.addColorStop(0.65, '#f59e0b'); // Mustard / Gold
        grad.addColorStop(1, '#ef4444'); // Red / High energy peak

        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.roundRect(x, y, barWidth, barHeight, [barWidth / 2]);
        ctx.fill();
      }

      animFrameIdRef.current = requestAnimationFrame(render);
    };

    render();

    return () => {
      if (animFrameIdRef.current) {
        cancelAnimationFrame(animFrameIdRef.current);
      }
    };
  }, [analyserNode, isRecording, barCount, height]);

  return (
    <div className="w-full flex justify-center items-center py-2">
      <div className="w-full max-w-md px-4">
        <canvas
          ref={canvasRef}
          style={{ width: '100%', height: `${height}px` }}
          className="rounded-xl bg-stone-100/80 shadow-inner"
        />
      </div>
    </div>
  );
};
