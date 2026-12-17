import { useEffect, useRef, useState } from "react";
import type { SystemStatus } from "../types/kuro";

interface WsPayload {
  type: "frame" | "status";
  frame?: string;
  status: SystemStatus;
}

export function useKuroStream() {
  const [frameSrc, setFrameSrc] = useState<string | null>(null);
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [wsConnected, setWsConnected] = useState(false);
  const retryTimer = useRef<number | null>(null);

  useEffect(() => {
    let active = true;
    let ws: WebSocket | null = null;

    const connect = () => {
      if (!active) return;
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = `${proto}//${window.location.host}/ws/video`;
      ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        if (active) setWsConnected(true);
      };

      ws.onmessage = (ev) => {
        if (!active) return;
        try {
          const data: WsPayload = JSON.parse(ev.data);
          if (data.status) setStatus(data.status);
          if (data.type === "frame" && data.frame) {
            setFrameSrc(`data:image/jpeg;base64,${data.frame}`);
          }
        } catch {
          // ignore malformed frame packet
        }
      };

      ws.onclose = () => {
        if (!active) return;
        setWsConnected(false);
        retryTimer.current = window.setTimeout(connect, 1500);
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      active = false;
      if (retryTimer.current !== null) {
        clearTimeout(retryTimer.current);
      }
      ws?.close();
    };
  }, []);

  return { frameSrc, status, wsConnected };
}
