import React, { useMemo } from 'react';
import { Html } from '@react-three/drei';
import type { AisleLabel, Parcel, Station } from '../../types/warehouse';
import { CELL_SIZE, gridToWorld } from './coords';

interface Props {
  rows: number;
  cols: number;
  stations: Station[];
  aisleLabels: AisleLabel[];
  parcels: Parcel[];
  onFloorClick?: (row: number, col: number) => void;
  placeMode?: boolean;
}

export const WarehouseInterior: React.FC<Props> = ({
  rows,
  cols,
  stations,
  aisleLabels,
  parcels,
  onFloorClick,
  placeMode,
}) => {
  const width = cols * CELL_SIZE;
  const depth = rows * CELL_SIZE;

  const aisle9Coords = useMemo(() => {
    const [x, z] = gridToWorld(6.5, 7, rows, cols);
    return { x, z };
  }, [rows, cols]);

  // Subtle floor grid markings along cell boundaries
  const gridLines = useMemo(() => {
    const lines: Array<{ pos: [number, number, number]; size: [number, number] }> = [];
    for (let r = 0; r <= rows; r++) {
      const z = (r - rows / 2) * CELL_SIZE;
      lines.push({ pos: [0, 0.012, z], size: [width, 0.03] });
    }
    for (let c = 0; c <= cols; c++) {
      const x = (c - cols / 2) * CELL_SIZE;
      lines.push({ pos: [x, 0.012, 0], size: [0.03, depth] });
    }
    return lines;
  }, [rows, cols, width, depth]);

  const waitingParcels = useMemo(
    () => parcels.filter((p) => p.state === 'AT_PICKUP' || p.state === 'ASSIGNED'),
    [parcels],
  );

  return (
    <group>
      {/* Main industrial epoxy concrete slab */}
      <mesh
        rotation={[-Math.PI / 2, 0, 0]}
        position={[0, 0, 0]}
        receiveShadow
        onClick={(e) => {
          if (!onFloorClick) return;
          e.stopPropagation();
          const pt = e.point;
          const col = Math.round(pt.x / CELL_SIZE + (cols - 1) / 2);
          const row = Math.round(pt.z / CELL_SIZE + (rows - 1) / 2);
          if (row >= 0 && row < rows && col >= 0 && col < cols) {
            onFloorClick(row, col);
          }
        }}
      >
        <planeGeometry args={[width + 6, depth + 6]} />
        <meshStandardMaterial
          color={placeMode ? '#182436' : '#141c28'}
          roughness={0.55}
          metalness={0.18}
        />
      </mesh>

      {/* Outer dark asphalt apron */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]} receiveShadow>
        <planeGeometry args={[width + 60, depth + 60]} />
        <meshStandardMaterial color="#070b12" roughness={0.95} metalness={0.05} />
      </mesh>

      {/* Subtle cell navigation grid */}
      {gridLines.map((line, i) => (
        <mesh key={i} rotation={[-Math.PI / 2, 0, 0]} position={line.pos}>
          <planeGeometry args={line.size} />
          <meshBasicMaterial color="#25364f" transparent opacity={0.42} />
        </mesh>
      ))}

      {/* AISLE 9 Signature illuminated corridor strip */}
      <group position={[aisle9Coords.x, 0.018, aisle9Coords.z]}>
        <mesh rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[CELL_SIZE - 0.12, CELL_SIZE * 4]} />
          <meshBasicMaterial color="#f59e0b" transparent opacity={0.09} />
        </mesh>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[-CELL_SIZE / 2 + 0.08, 0.002, 0]}>
          <planeGeometry args={[0.08, CELL_SIZE * 4]} />
          <meshBasicMaterial color="#f59e0b" transparent opacity={0.75} />
        </mesh>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[CELL_SIZE / 2 - 0.08, 0.002, 0]}>
          <planeGeometry args={[0.08, CELL_SIZE * 4]} />
          <meshBasicMaterial color="#f59e0b" transparent opacity={0.75} />
        </mesh>
      </group>

      {/* Main safety pedestrian perimeter lines */}
      {[
        { pos: [0, 0.02, -depth / 2 + 0.12] as [number, number, number], size: [width, 0.12] as [number, number] },
        { pos: [0, 0.02, depth / 2 - 0.12] as [number, number, number], size: [width, 0.12] as [number, number] },
        { pos: [-width / 2 + 0.12, 0.02, 0] as [number, number, number], size: [0.12, depth] as [number, number] },
        { pos: [width / 2 - 0.12, 0.02, 0] as [number, number, number], size: [0.12, depth] as [number, number] },
      ].map((s, idx) => (
        <mesh key={idx} rotation={[-Math.PI / 2, 0, 0]} position={s.pos}>
          <planeGeometry args={s.size} />
          <meshBasicMaterial color="#eab308" transparent opacity={0.5} />
        </mesh>
      ))}

      {/* Packing / Delivery Stations */}
      {stations.map((st) => {
        const [x, z] = gridToWorld(st.row, st.col, rows, cols);
        return (
          <group key={st.id} position={[x, 0, z]}>
            {/* Illuminated dock pad */}
            <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.025, 0]} receiveShadow>
              <planeGeometry args={[CELL_SIZE * 0.96, CELL_SIZE * 0.96]} />
              <meshStandardMaterial
                color={st.color}
                emissive={st.color}
                emissiveIntensity={0.28}
                roughness={0.4}
                transparent
                opacity={0.42}
              />
            </mesh>
            {/* Corner safety bollards */}
            {[
              [-0.82, -0.82],
              [0.82, -0.82],
              [-0.82, 0.82],
              [0.82, 0.82],
            ].map(([bx, bz], i) => (
              <mesh key={i} position={[bx, 0.28, bz]} castShadow>
                <cylinderGeometry args={[0.06, 0.07, 0.56, 12]} />
                <meshStandardMaterial color="#facc15" roughness={0.4} metalness={0.3} />
              </mesh>
            ))}
            {/* Overhead station sign gantry */}
            <mesh position={[0, 1.35, -0.95]} castShadow>
              <boxGeometry args={[1.7, 0.42, 0.1]} />
              <meshStandardMaterial color="#0f172a" roughness={0.4} metalness={0.6} />
            </mesh>
            <mesh position={[0, 1.35, -0.89]}>
              <planeGeometry args={[1.62, 0.34]} />
              <meshBasicMaterial color={st.color} transparent opacity={0.22} />
            </mesh>
            <mesh position={[-0.82, 0.68, -0.95]} castShadow>
              <boxGeometry args={[0.08, 1.36, 0.08]} />
              <meshStandardMaterial color="#334155" metalness={0.7} roughness={0.3} />
            </mesh>
            <mesh position={[0.82, 0.68, -0.95]} castShadow>
              <boxGeometry args={[0.08, 1.36, 0.08]} />
              <meshStandardMaterial color="#334155" metalness={0.7} roughness={0.3} />
            </mesh>
            <Html position={[0, 1.85, -0.9]} center distanceFactor={22} zIndexRange={[10, 0]}>
              <div
                className="pointer-events-none whitespace-nowrap rounded border px-2 py-0.5 font-mono text-[10px] font-semibold tracking-wider text-white shadow-lg"
                style={{
                  backgroundColor: 'rgba(10,16,28,0.88)',
                  borderColor: st.color,
                  boxShadow: `0 0 12px ${st.color}44`,
                }}
              >
                {st.name.toUpperCase()}
              </div>
            </Html>
          </group>
        );
      })}

      {/* Waiting Parcels staged at pickup bays */}
      {waitingParcels.map((p) => {
        const [x, z] = gridToWorld(p.pickup_row, p.pickup_col, rows, cols);
        return (
          <group key={p.id} position={[x, 0, z]}>
            {/* Subtle pickup target ring */}
            <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.024, 0]}>
              <ringGeometry args={[0.58, 0.72, 24]} />
              <meshBasicMaterial color={p.color} transparent opacity={0.65} />
            </mesh>
            {/* Low pallet base */}
            <mesh position={[0, 0.06, 0]} castShadow receiveShadow>
              <boxGeometry args={[0.92, 0.1, 0.92]} />
              <meshStandardMaterial color="#78512f" roughness={0.85} />
            </mesh>
            {/* Cardboard shipping box */}
            <mesh position={[0, 0.34, 0]} castShadow receiveShadow>
              <boxGeometry args={[0.68, 0.46, 0.62]} />
              <meshStandardMaterial color="#c49562" roughness={0.82} />
            </mesh>
            {/* Packing tape + parcel color label */}
            <mesh position={[0, 0.572, 0]} rotation={[-Math.PI / 2, 0, 0]}>
              <planeGeometry args={[0.66, 0.12]} />
              <meshStandardMaterial color={p.color} roughness={0.5} />
            </mesh>
            <mesh position={[0, 0.34, 0.315]}>
              <planeGeometry args={[0.26, 0.16]} />
              <meshStandardMaterial color="#f8fafc" roughness={0.6} />
            </mesh>
            <Html position={[0, 0.92, 0]} center distanceFactor={24} zIndexRange={[5, 0]}>
              <div
                className="pointer-events-none whitespace-nowrap rounded px-1.5 py-0.5 font-mono text-[9px] font-semibold text-white"
                style={{
                  backgroundColor: 'rgba(15,23,42,0.86)',
                  border: `1px solid ${p.color}`,
                }}
              >
                {p.id} {p.state === 'ASSIGNED' ? '• QUEUED' : ''}
              </div>
            </Html>
          </group>
        );
      })}

      {/* Aisle numbering signage */}
      {aisleLabels.map((lbl) => {
        const [x, z] = gridToWorld(lbl.row, lbl.col, rows, cols);
        return (
          <Html
            key={lbl.label}
            position={[x, lbl.highlight ? 3.85 : 0.1, z]}
            center
            distanceFactor={26}
            zIndexRange={[1, 0]}
          >
            <div
              className={`pointer-events-none whitespace-nowrap rounded px-1.5 py-0.5 font-mono text-[10px] font-bold tracking-widest ${
                lbl.highlight
                  ? 'border border-amber-400/80 bg-amber-500/20 text-amber-200 shadow-[0_0_16px_rgba(245,158,11,0.35)]'
                  : 'bg-slate-900/65 text-slate-400'
              }`}
            >
              {lbl.label}
            </div>
          </Html>
        );
      })}

      {/* Industrial perimeter walls (north & west & east tall; south low cut-away for camera visibility) */}
      <mesh position={[0, 3.5, -depth / 2 - 2.6]} receiveShadow castShadow>
        <boxGeometry args={[width + 5.6, 7, 0.5]} />
        <meshStandardMaterial color="#182230" roughness={0.8} metalness={0.3} />
      </mesh>
      <mesh position={[-width / 2 - 2.6, 3.5, 0]} receiveShadow castShadow>
        <boxGeometry args={[0.5, 7, depth + 5.6]} />
        <meshStandardMaterial color="#151f2d" roughness={0.82} metalness={0.3} />
      </mesh>
      <mesh position={[width / 2 + 2.6, 3.5, 0]} receiveShadow castShadow>
        <boxGeometry args={[0.5, 7, depth + 5.6]} />
        <meshStandardMaterial color="#151f2d" roughness={0.82} metalness={0.3} />
      </mesh>
      {/* Low industrial baseboard safety wall on south edge */}
      <mesh position={[0, 0.35, depth / 2 + 2.6]} receiveShadow>
        <boxGeometry args={[width + 5.6, 0.7, 0.4]} />
        <meshStandardMaterial color="#1e293b" roughness={0.7} metalness={0.4} />
      </mesh>

      {/* High-bay illuminated signage band on north wall */}
      <mesh position={[0, 5.4, -depth / 2 - 2.3]}>
        <boxGeometry args={[width - 2, 0.32, 0.08]} />
        <meshStandardMaterial color="#06b6d4" emissive="#06b6d4" emissiveIntensity={0.8} />
      </mesh>
      <Html position={[0, 5.95, -depth / 2 - 2.15]} center distanceFactor={30} zIndexRange={[2, 0]}>
        <div className="pointer-events-none whitespace-nowrap font-mono text-xs font-bold tracking-[0.35em] text-cyan-200/80">
          AISLE 9 · AUTONOMOUS FULFILLMENT TWIN
        </div>
      </Html>

      {/* Overhead steel ceiling trusses & warm high-bay LEDs */}
      {[-9, -3, 3, 9].map((zOff) => (
        <group key={zOff} position={[0, 6.75, zOff]}>
          <mesh>
            <boxGeometry args={[width + 4.8, 0.16, 0.22]} />
            <meshStandardMaterial color="#253244" metalness={0.75} roughness={0.35} />
          </mesh>
          {[-10, 0, 10].map((xOff) => (
            <mesh key={xOff} position={[xOff, -0.14, 0]}>
              <boxGeometry args={[1.6, 0.08, 0.42]} />
              <meshStandardMaterial color="#e0f2fe" emissive="#bae6fd" emissiveIntensity={1.4} />
            </mesh>
          ))}
        </group>
      ))}
    </group>
  );
};
