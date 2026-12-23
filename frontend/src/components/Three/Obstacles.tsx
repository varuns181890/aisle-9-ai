import React, { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { Html } from '@react-three/drei';
import type { Mesh } from 'three';
import type { Obstacle } from '../../types/warehouse';
import { CELL_SIZE, gridToWorld } from './coords';

interface Props {
  obstacles: Obstacle[];
  rows: number;
  cols: number;
  onRemoveObstacle?: (row: number, col: number) => void;
}

const DynamicObstacleItem: React.FC<{
  obs: Obstacle;
  rows: number;
  cols: number;
  onRemove?: (row: number, col: number) => void;
}> = ({ obs, rows, cols, onRemove }) => {
  const [x, z] = gridToWorld(obs.row, obs.col, rows, cols);
  const pulseRef = useRef<Mesh>(null);

  useFrame((state) => {
    if (pulseRef.current) {
      const s = 1 + Math.sin(state.clock.elapsedTime * 5) * 0.08;
      pulseRef.current.scale.set(s, 1, s);
    }
  });

  return (
    <group
      position={[x, 0, z]}
      onClick={(e) => {
        if (onRemove) {
          e.stopPropagation();
          onRemove(obs.row, obs.col);
        }
      }}
    >
      {/* Pulsing hazard footprint */}
      <mesh ref={pulseRef} rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.03, 0]}>
        <ringGeometry args={[0.72, 0.92, 4]} />
        <meshBasicMaterial color="#ef4444" transparent opacity={0.75} />
      </mesh>

      {obs.obstacle_type === 'SPILL' ? (
        <group>
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.028, 0]}>
            <circleGeometry args={[0.75, 24]} />
            <meshStandardMaterial
              color="#0284c7"
              roughness={0.08}
              metalness={0.85}
              transparent
              opacity={0.78}
            />
          </mesh>
          <mesh position={[-0.45, 0.25, -0.45]} castShadow>
            <coneGeometry args={[0.14, 0.5, 12]} />
            <meshStandardMaterial color="#f97316" roughness={0.4} />
          </mesh>
        </group>
      ) : obs.obstacle_type === 'CONES' ? (
        <group>
          {[
            [-0.4, -0.35],
            [0.42, -0.3],
            [0, 0.4],
          ].map(([cx, cz], i) => (
            <group key={i} position={[cx, 0, cz]}>
              <mesh position={[0, 0.04, 0]} castShadow>
                <boxGeometry args={[0.32, 0.06, 0.32]} />
                <meshStandardMaterial color="#1f2937" />
              </mesh>
              <mesh position={[0, 0.3, 0]} castShadow>
                <coneGeometry args={[0.14, 0.52, 16]} />
                <meshStandardMaterial color="#f97316" roughness={0.45} />
              </mesh>
              <mesh position={[0, 0.32, 0]}>
                <cylinderGeometry args={[0.085, 0.105, 0.08, 16]} />
                <meshStandardMaterial color="#f8fafc" emissive="#f8fafc" emissiveIntensity={0.2} />
              </mesh>
            </group>
          ))}
        </group>
      ) : obs.obstacle_type === 'BARRIER' ? (
        <group>
          <mesh position={[0, 0.42, 0]} castShadow receiveShadow>
            <boxGeometry args={[CELL_SIZE * 0.84, 0.78, 0.48]} />
            <meshStandardMaterial color="#dc2626" roughness={0.5} />
          </mesh>
          <mesh position={[0, 0.45, 0.245]}>
            <planeGeometry args={[1.5, 0.22]} />
            <meshStandardMaterial color="#f8fafc" roughness={0.4} />
          </mesh>
          <mesh position={[0, 0.45, -0.245]} rotation={[0, Math.PI, 0]}>
            <planeGeometry args={[1.5, 0.22]} />
            <meshStandardMaterial color="#f8fafc" roughness={0.4} />
          </mesh>
        </group>
      ) : (
        /* Dropped Pallet */
        <group>
          <mesh position={[0, 0.09, 0]} castShadow receiveShadow>
            <boxGeometry args={[1.38, 0.16, 1.38]} />
            <meshStandardMaterial color="#7a5230" roughness={0.86} />
          </mesh>
          <mesh position={[-0.25, 0.52, -0.15]} castShadow receiveShadow>
            <boxGeometry args={[0.74, 0.7, 0.78]} />
            <meshStandardMaterial color="#b4834c" roughness={0.82} />
          </mesh>
          <mesh position={[0.34, 0.46, 0.28]} castShadow receiveShadow>
            <boxGeometry args={[0.56, 0.58, 0.58]} />
            <meshStandardMaterial color="#9c6e3b" roughness={0.82} />
          </mesh>
          {/* Hazard beacon */}
          <mesh position={[0.52, 0.36, -0.52]} castShadow>
            <coneGeometry args={[0.14, 0.48, 12]} />
            <meshStandardMaterial color="#f97316" emissive="#ea580c" emissiveIntensity={0.35} />
          </mesh>
        </group>
      )}

      <Html position={[0, 1.25, 0]} center distanceFactor={24} zIndexRange={[8, 0]}>
        <div className="cursor-pointer whitespace-nowrap rounded border border-red-400/80 bg-red-950/90 px-1.5 py-0.5 font-mono text-[9px] font-semibold text-red-200 shadow-lg">
          {obs.obstacle_type} ({obs.row},{obs.col}) · Click to clear
        </div>
      </Html>
    </group>
  );
};

export const Obstacles: React.FC<Props> = ({ obstacles, rows, cols, onRemoveObstacle }) => {
  const dynamicObs = useMemo(() => obstacles.filter((o) => o.dynamic), [obstacles]);
  return (
    <group>
      {dynamicObs.map((obs) => (
        <DynamicObstacleItem
          key={obs.id}
          obs={obs}
          rows={rows}
          cols={cols}
          onRemove={onRemoveObstacle}
        />
      ))}
    </group>
  );
};
