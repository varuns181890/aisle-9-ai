import React, { useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { Html, Line } from '@react-three/drei';
import * as THREE from 'three';
import type { Robot } from '../../types/warehouse';
import { gridToWorld, STATE_COLORS } from './coords';

interface Props {
  robots: Robot[];
  rows: number;
  cols: number;
  selectedRobotId: string | null;
  onSelectRobot: (robotId: string) => void;
  robotWorldPositionsRef: React.MutableRefObject<Record<string, THREE.Vector3>>;
}

const SingleRobot: React.FC<{
  robot: Robot;
  rows: number;
  cols: number;
  selected: boolean;
  onSelect: () => void;
  worldPositionsRef: React.MutableRefObject<Record<string, THREE.Vector3>>;
}> = ({ robot, rows, cols, selected, onSelect, worldPositionsRef }) => {
  const groupRef = useRef<THREE.Group>(null);
  const lidarRef = useRef<THREE.Mesh>(null);
  const liftRef = useRef<THREE.Mesh>(null);

  const [targetX, targetZ] = gridToWorld(robot.row, robot.col, rows, cols);
  const stateColor = STATE_COLORS[robot.state] || robot.accent_color;

  // Initialize ref immediately so follow camera works on frame 1
  if (!worldPositionsRef.current[robot.id]) {
    worldPositionsRef.current[robot.id] = new THREE.Vector3(targetX, 0, targetZ);
  }

  useFrame((state, rawDelta) => {
    const delta = Math.min(rawDelta, 0.08);
    if (groupRef.current) {
      const pos = groupRef.current.position;
      const lerpFactor = 1 - Math.exp(-delta * 6.5);
      pos.x = THREE.MathUtils.lerp(pos.x, targetX, lerpFactor);
      pos.z = THREE.MathUtils.lerp(pos.z, targetZ, lerpFactor);

      // Smooth angle wrap
      let diff = robot.heading - groupRef.current.rotation.y;
      while (diff > Math.PI) diff -= Math.PI * 2;
      while (diff < -Math.PI) diff += Math.PI * 2;
      groupRef.current.rotation.y += diff * Math.min(1, delta * 9);

      worldPositionsRef.current[robot.id].copy(pos);
    }

    if (lidarRef.current) {
      lidarRef.current.rotation.y += delta * 5.2;
    }

    if (liftRef.current) {
      const targetY =
        robot.state === 'PICKING_UP' || robot.state === 'DELIVERING'
          ? 0.56 + Math.sin(state.clock.elapsedTime * 8) * 0.05
          : robot.carrying_parcel_id
          ? 0.52
          : 0.42;
      liftRef.current.position.y = THREE.MathUtils.lerp(liftRef.current.position.y, targetY, delta * 8);
    }
  });

  // Render planned A* path ribbon
  const pathPoints = useMemo(() => {
    if (!robot.planned_path || robot.planned_path.length < 2) return null;
    return robot.planned_path.map(([r, c]) => {
      const [px, pz] = gridToWorld(r, c, rows, cols);
      return [px, 0.06, pz] as [number, number, number];
    });
  }, [robot.planned_path, rows, cols]);

  return (
    <group>
      {/* Planned A* path preview */}
      {pathPoints && (
        <Line
          points={pathPoints}
          color={stateColor}
          lineWidth={selected ? 3.2 : 2.0}
          transparent
          opacity={selected ? 0.92 : 0.52}
          dashed
          dashScale={1.8}
          dashSize={0.5}
          gapSize={0.35}
        />
      )}

      {/* Robot articulated 3D body */}
      <group
        ref={groupRef}
        position={[targetX, 0, targetZ]}
        onClick={(e) => {
          e.stopPropagation();
          onSelect();
        }}
      >
        {/* Selection halo */}
        {selected && (
          <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.035, 0]}>
            <ringGeometry args={[0.88, 1.02, 32]} />
            <meshBasicMaterial color="#38bdf8" transparent opacity={0.9} />
          </mesh>
        )}

        {/* Base undercarriage */}
        <mesh position={[0, 0.14, 0]} castShadow receiveShadow>
          <boxGeometry args={[1.08, 0.16, 1.28]} />
          <meshStandardMaterial color="#111827" roughness={0.55} metalness={0.75} />
        </mesh>

        {/* 4 Industrial drive wheels */}
        {[
          [-0.56, -0.36],
          [0.56, -0.36],
          [-0.56, 0.36],
          [0.56, 0.36],
        ].map(([wx, wz], idx) => (
          <mesh key={idx} position={[wx, 0.14, wz]} rotation={[0, 0, Math.PI / 2]} castShadow>
            <cylinderGeometry args={[0.14, 0.14, 0.12, 16]} />
            <meshStandardMaterial color="#0f172a" roughness={0.9} />
          </mesh>
        ))}

        {/* Main armored AMR shell */}
        <mesh position={[0, 0.3, 0]} castShadow receiveShadow>
          <boxGeometry args={[1.04, 0.2, 1.22]} />
          <meshStandardMaterial color="#e2e8f0" roughness={0.35} metalness={0.45} />
        </mesh>

        {/* Accent stripe bumper matching robot identity */}
        <mesh position={[0, 0.25, 0]}>
          <boxGeometry args={[1.09, 0.06, 1.27]} />
          <meshStandardMaterial
            color={robot.accent_color}
            emissive={robot.accent_color}
            emissiveIntensity={0.35}
            roughness={0.3}
          />
        </mesh>

        {/* Glowing side LED status strips */}
        <mesh position={[0, 0.34, 0.62]}>
          <boxGeometry args={[0.84, 0.055, 0.03]} />
          <meshStandardMaterial
            color={stateColor}
            emissive={stateColor}
            emissiveIntensity={1.6}
          />
        </mesh>
        <mesh position={[0, 0.34, -0.62]}>
          <boxGeometry args={[0.84, 0.055, 0.03]} />
          <meshStandardMaterial
            color={stateColor}
            emissive={stateColor}
            emissiveIntensity={1.2}
          />
        </mesh>

        {/* Rotating LiDAR safety turret on front nose */}
        <mesh ref={lidarRef} position={[0, 0.44, 0.46]} castShadow>
          <cylinderGeometry args={[0.12, 0.13, 0.12, 16]} />
          <meshStandardMaterial color="#0f172a" metalness={0.85} roughness={0.2} />
        </mesh>
        <mesh position={[0, 0.44, 0.46]}>
          <cylinderGeometry args={[0.132, 0.132, 0.03, 16]} />
          <meshStandardMaterial color={stateColor} emissive={stateColor} emissiveIntensity={1.4} />
        </mesh>

        {/* Front floor projection headlight glow */}
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.028, 0.95]}>
          <planeGeometry args={[0.82, 0.72]} />
          <meshBasicMaterial color={stateColor} transparent opacity={0.14} />
        </mesh>

        {/* Animated hydraulic lifting deck */}
        <mesh ref={liftRef} position={[0, 0.42, -0.05]} castShadow receiveShadow>
          <boxGeometry args={[0.92, 0.07, 0.94]} />
          <meshStandardMaterial color="#334155" metalness={0.75} roughness={0.3} />
        </mesh>

        {/* Carried parcel sits cleanly atop the lifting deck */}
        {robot.carrying_parcel_id && (
          <group position={[0, 0.76, -0.05]}>
            <mesh castShadow receiveShadow>
              <boxGeometry args={[0.68, 0.48, 0.64]} />
              <meshStandardMaterial color="#c99963" roughness={0.82} />
            </mesh>
            <mesh position={[0, 0.245, 0]} rotation={[-Math.PI / 2, 0, 0]}>
              <planeGeometry args={[0.66, 0.12]} />
              <meshStandardMaterial color="#f59e0b" roughness={0.5} />
            </mesh>
          </group>
        )}

        {/* Crisp telemetry badge above robot */}
        <Html position={[0, robot.carrying_parcel_id ? 1.48 : 1.15, 0]} center distanceFactor={22} zIndexRange={[15, 0]}>
          <div
            className={`pointer-events-none whitespace-nowrap rounded-md border px-1.5 py-0.5 font-mono text-[10px] font-semibold shadow-lg transition-all ${
              selected ? 'scale-110 ring-1 ring-cyan-400' : ''
            }`}
            style={{
              backgroundColor: 'rgba(8, 13, 22, 0.9)',
              borderColor: stateColor,
              color: '#f8fafc',
            }}
          >
            <span style={{ color: robot.accent_color }}>{robot.id}</span>
            <span className="mx-1 text-slate-500">·</span>
            <span style={{ color: stateColor }}>{robot.state.replace(/_/g, ' ')}</span>
            {robot.carrying_parcel_id && (
              <span className="ml-1 rounded bg-amber-500/25 px-1 text-[8px] text-amber-200">
                {robot.carrying_parcel_id}
              </span>
            )}
          </div>
        </Html>
      </group>
    </group>
  );
};

export const AutonomousRobots: React.FC<Props> = ({
  robots,
  rows,
  cols,
  selectedRobotId,
  onSelectRobot,
  robotWorldPositionsRef,
}) => {
  return (
    <group>
      {robots.map((robot) => (
        <SingleRobot
          key={robot.id}
          robot={robot}
          rows={rows}
          cols={cols}
          selected={selectedRobotId === robot.id}
          onSelect={() => onSelectRobot(robot.id)}
          worldPositionsRef={robotWorldPositionsRef}
        />
      ))}
    </group>
  );
};
