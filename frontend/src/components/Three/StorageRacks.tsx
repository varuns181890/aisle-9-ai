import React, { useMemo } from 'react';
import type { Obstacle } from '../../types/warehouse';
import { CELL_SIZE, gridToWorld } from './coords';

interface Props {
  obstacles: Obstacle[];
  rows: number;
  cols: number;
}

const BOX_COLORS = ['#b88958', '#c69967', '#a6794b', '#94a3b8', '#b08455', '#8f6b43'];

export const StorageRacks: React.FC<Props> = ({ obstacles, rows, cols }) => {
  const racks = useMemo(() => obstacles.filter((o) => !o.dynamic && o.obstacle_type === 'RACK'), [obstacles]);
  const pillars = useMemo(() => obstacles.filter((o) => !o.dynamic && o.obstacle_type === 'PILLAR'), [obstacles]);

  return (
    <group>
      {racks.map((rack) => {
        const [x, z] = gridToWorld(rack.row, rack.col, rows, cols);
        const seed = (rack.row * 31 + rack.col * 17) % BOX_COLORS.length;
        const boxColor1 = BOX_COLORS[seed];
        const boxColor2 = BOX_COLORS[(seed + 2) % BOX_COLORS.length];
        const boxColor3 = BOX_COLORS[(seed + 4) % BOX_COLORS.length];

        return (
          <group key={rack.id} position={[x, 0, z]}>
            {/* 4 Upright steel posts */}
            {[
              [-0.84, -0.84],
              [0.84, -0.84],
              [-0.84, 0.84],
              [0.84, 0.84],
            ].map(([px, pz], idx) => (
              <mesh key={idx} position={[px, 1.55, pz]} castShadow receiveShadow>
                <boxGeometry args={[0.1, 3.1, 0.1]} />
                <meshStandardMaterial color="#1e3a5f" metalness={0.75} roughness={0.32} />
              </mesh>
            ))}

            {/* 3 Tier cross-beams (classic industrial safety orange) */}
            {[0.45, 1.5, 2.55].map((yLevel, idx) => (
              <group key={idx} position={[0, yLevel, 0]}>
                <mesh castShadow receiveShadow position={[0, 0, -0.84]}>
                  <boxGeometry args={[1.78, 0.1, 0.08]} />
                  <meshStandardMaterial color="#ea580c" metalness={0.45} roughness={0.45} />
                </mesh>
                <mesh castShadow receiveShadow position={[0, 0, 0.84]}>
                  <boxGeometry args={[1.78, 0.1, 0.08]} />
                  <meshStandardMaterial color="#ea580c" metalness={0.45} roughness={0.45} />
                </mesh>
                {/* Steel wire deck */}
                <mesh position={[0, 0.04, 0]} receiveShadow>
                  <boxGeometry args={[1.7, 0.04, 1.66]} />
                  <meshStandardMaterial color="#334155" metalness={0.6} roughness={0.5} />
                </mesh>
              </group>
            ))}

            {/* Tier 1 pallet + cartons */}
            <mesh position={[-0.34, 0.78, 0]} castShadow receiveShadow>
              <boxGeometry args={[0.72, 0.56, 0.88]} />
              <meshStandardMaterial color={boxColor1} roughness={0.85} />
            </mesh>
            <mesh position={[0.38, 0.72, 0.15]} castShadow receiveShadow>
              <boxGeometry args={[0.56, 0.44, 0.7]} />
              <meshStandardMaterial color={boxColor2} roughness={0.85} />
            </mesh>

            {/* Tier 2 pallet + cartons */}
            <mesh position={[0.1, 1.86, -0.1]} castShadow receiveShadow>
              <boxGeometry args={[1.18, 0.62, 0.96]} />
              <meshStandardMaterial color={boxColor3} roughness={0.82} />
            </mesh>

            {/* Tier 3 top pallet cargo */}
            {(rack.row + rack.col) % 2 === 0 ? (
              <mesh position={[-0.2, 2.86, 0]} castShadow receiveShadow>
                <boxGeometry args={[0.88, 0.52, 0.92]} />
                <meshStandardMaterial color={boxColor2} roughness={0.84} />
              </mesh>
            ) : (
              <group>
                <mesh position={[-0.34, 2.82, 0]} castShadow receiveShadow>
                  <boxGeometry args={[0.62, 0.46, 0.72]} />
                  <meshStandardMaterial color={boxColor1} roughness={0.85} />
                </mesh>
                <mesh position={[0.34, 2.86, 0]} castShadow receiveShadow>
                  <boxGeometry args={[0.58, 0.52, 0.76]} />
                  <meshStandardMaterial color="#475569" roughness={0.6} metalness={0.25} />
                </mesh>
              </group>
            )}

            {/* Rack floor footprint marker */}
            <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.015, 0]}>
              <planeGeometry args={[CELL_SIZE - 0.08, CELL_SIZE - 0.08]} />
              <meshBasicMaterial color="#0f172a" transparent opacity={0.55} />
            </mesh>
          </group>
        );
      })}

      {/* Structural Steel Pillars */}
      {pillars.map((pillar) => {
        const [x, z] = gridToWorld(pillar.row, pillar.col, rows, cols);
        return (
          <group key={pillar.id} position={[x, 0, z]}>
            {/* Safety yellow base plinth */}
            <mesh position={[0, 0.42, 0]} castShadow receiveShadow>
              <boxGeometry args={[0.96, 0.84, 0.96]} />
              <meshStandardMaterial color="#eab308" roughness={0.5} metalness={0.2} />
            </mesh>
            {/* Dark stripe collar */}
            <mesh position={[0, 0.9, 0]} castShadow>
              <boxGeometry args={[0.9, 0.14, 0.9]} />
              <meshStandardMaterial color="#111827" roughness={0.6} />
            </mesh>
            {/* Steel column shaft */}
            <mesh position={[0, 3.8, 0]} castShadow receiveShadow>
              <boxGeometry args={[0.64, 5.7, 0.64]} />
              <meshStandardMaterial color="#334155" metalness={0.78} roughness={0.32} />
            </mesh>
          </group>
        );
      })}
    </group>
  );
};
