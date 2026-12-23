import { resolveWsUrl } from './api';
import type { SimulationEvent, WarehouseStateSnapshot } from '../types/warehouse';

export type WsConnectionStatus = 'connecting' | 'connected' | 'reconnecting' | 'disconnected';

interface WsCallbacks {
  onState: (snapshot: WarehouseStateSnapshot) => void;
  onEvent: (event: SimulationEvent) => void;
  onStatus: (status: WsConnectionStatus) => void;
}

export class WarehouseWsClient {
  private ws: WebSocket | null = null;
  private reconnectTimer: number | null = null;
  private pingTimer: number | null = null;
  private closedByCaller = false;
  private attempts = 0;
  private callbacks: WsCallbacks;

  constructor(callbacks: WsCallbacks) {
    this.callbacks = callbacks;
  }

  public connect(): void {
    this.closedByCaller = false;
    this.openSocket();
  }

  private openSocket(): void {
    if (this.closedByCaller) return;
    this.callbacks.onStatus(this.attempts === 0 ? 'connecting' : 'reconnecting');

    try {
      const ws = new WebSocket(resolveWsUrl());
      this.ws = ws;

      ws.onopen = () => {
        this.attempts = 0;
        this.callbacks.onStatus('connected');
        this.clearPing();
        this.pingTimer = window.setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 18000);
      };

      ws.onmessage = (msg) => {
        try {
          const parsed = JSON.parse(msg.data) as {
            type: string;
            data?: unknown;
          };
          if (parsed.type === 'state_update' && parsed.data) {
            this.callbacks.onState(parsed.data as WarehouseStateSnapshot);
          } else if (parsed.type === 'event' && parsed.data) {
            this.callbacks.onEvent(parsed.data as SimulationEvent);
          }
        } catch {
          // ignore malformed messages
        }
      };

      ws.onclose = () => {
        this.clearPing();
        if (this.closedByCaller) {
          this.callbacks.onStatus('disconnected');
          return;
        }
        this.scheduleReconnect();
      };

      ws.onerror = () => {
        ws.close();
      };
    } catch {
      this.scheduleReconnect();
    }
  }

  private scheduleReconnect(): void {
    this.clearReconnect();
    this.attempts += 1;
    const delay = Math.min(8000, 750 * Math.pow(1.4, Math.min(this.attempts, 6)));
    this.callbacks.onStatus('reconnecting');
    this.reconnectTimer = window.setTimeout(() => this.openSocket(), delay);
  }

  private clearReconnect(): void {
    if (this.reconnectTimer !== null) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }

  private clearPing(): void {
    if (this.pingTimer !== null) {
      window.clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
  }

  public disconnect(): void {
    this.closedByCaller = true;
    this.clearReconnect();
    this.clearPing();
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
  }
}
