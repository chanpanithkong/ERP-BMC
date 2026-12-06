'use client';

import { useEffect, useRef } from 'react';

/**
 * Hardware HID Keyboard-Wedge Barcode Scanner Hook (SRS M08 / M10 / NFR <50ms burst detection).
 * Captures fast sequential keystrokes terminating in Enter/Tab without interfering with normal typing
 * inside textareas or multi-word inputs.
 */
export function useBarcodeScanner({
  onScan,
  enabled = true,
  minLength = 4,
  maxInterKeyMs = 55,
}: {
  onScan: (code: string) => void;
  enabled?: boolean;
  minLength?: number;
  maxInterKeyMs?: number;
}) {
  const onScanRef = useRef(onScan);
  onScanRef.current = onScan;

  useEffect(() => {
    if (!enabled) return;

    let buffer = '';
    let lastTs = 0;

    const reset = () => {
      buffer = '';
      lastTs = 0;
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName?.toLowerCase();
      if (tag === 'textarea') return;

      const now = performance.now();
      if (lastTs > 0 && now - lastTs > maxInterKeyMs) {
        buffer = '';
      }

      if (e.key === 'Enter' || e.key === 'Tab') {
        if (buffer.length >= minLength) {
          const code = buffer.trim();
          reset();
          if (tag === 'input') {
            e.preventDefault();
          }
          onScanRef.current(code);
          return;
        }
        reset();
        return;
      }

      if (e.key.length === 1) {
        buffer += e.key;
        lastTs = now;
      }
    };

    window.addEventListener('keydown', handleKeyDown, { capture: true });
    return () => window.removeEventListener('keydown', handleKeyDown, { capture: true });
  }, [enabled, minLength, maxInterKeyMs]);
}
