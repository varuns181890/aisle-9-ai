import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useFrame } from '@react-three/fiber';
import { Html } from '@react-three/drei';
import * as THREE from 'three';
import type { Obstacle, Robot } from '../../types/warehouse';
import { CELL_SIZE, gridToWorld, worldToGrid } from './coords';

interface Props {
  rows: number;
  cols: number;
  obstacles: Obstacle[];
  robots: Robot[];
  managerPoseRef: React.MutableRefObject<{ pos: THREE.Vector3; yaw: number }>;
  onNearbyRobotChange?: (robotId: string | null) => void;
  inputEnabled?: boolean;
}

export const ManagerAvatar: React.FC<Props> = ({
  rows,
  cols,
  obstacles,
  robots,
  managerPoseRef,
  onNearbyRobotChange,
  inputEnabled = true,
}) => {
  const groupRef = useRef<THREE.Group>(null);
  const leftLegRef = useRef<THREE.Mesh>(null);
  const rightLegRef = useRef<THREE.Mesh>(null);
  const leftArmRef = useRef<THREE.Mesh>(null);
  const rightArmRef = useRef<THREE.Group>(null);
  const bodyRef = useRef<THREE.Group>(null);

  const keysRef = useRef<Set<string>>(new Set());
  const walkPhaseRef = useRef(0);
  const lastNearbyRef = useRef<string | null>(null);
  const [nearbyLabel, setNearbyLabel] = useState<string | null>(null);

  // Blocked grid set for realistic aisle collision
  const blockedSet = useMemo(() => {
    const set = new Set<string>();
    for (const o of obstacles) {
      set.add(`${o.row},${o.col}`);
    }
    return set;
  }, [obstacles]);

  useEffect(() => {
    const [sx, sz] = gridToWorld(12, 7, rows, cols);
    managerPoseRef.current.pos.set(sx, 0, sz);
    managerPoseRef.current.yaw = Math.PI; // Facing north toward Aisle 9
  }, [rows, cols, managerPoseRef]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      keysRef.current.add(e.key.toLowerCase());
    };
    const onKeyUp = (e: KeyboardEvent) => {
      keysRef.current.delete(e.key.toLowerCase());
    };
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
    };
  }, []);

  const canOccupy = (x: number, z: number): boolean => {
    const halfW = (cols * CELL_SIZE) / 2 - 0.5;
    const halfD = (rows * CELL_SIZE) / 2 - 0.5;
    if (x < -halfW || x > halfW || z < -halfD || z > halfD) return false;
    const cell = worldToGrid(x, z, rows, cols);
    if (cell.row < 0 || cell.row >= rows || cell.col < 0 || cell.col >= cols) return false;
    if (blockedSet.has(`${cell.row},${cell.col}`)) return false;
    return true;
  };

  useFrame((state, rawDelta) => {
    const delta = Math.min(rawDelta, 0.08);
    const keys = keysRef.current;

    let moveX = 0;
    let moveZ = 0;
    if (inputEnabled) {
      if (keys.has('w') || keys.has('arrowup')) moveZ -= 1;
      if (keys.has('s') || keys.has('arrowdown')) moveZ += 1;
      if (keys.has('a') || keys.has('arrowleft')) moveX -= 1;
      if (keys.has('d') || keys.has('arrowright')) moveX += 1;
    }

    const moving = moveX !== 0 || moveZ !== 0;
    const speed = keys.has('shift') ? 7.2 : 4.4;
    const pose = managerPoseRef.current;

    if (moving) {
      const len = Math.hypot(moveX, moveZ);
      moveX /= len;
      moveZ /= len;

      const nx = pose.pos.x + moveX * speed * delta;
      const nz = pose.pos.z + moveZ * speed * delta;
      if (canOccupy(nx, pose.pos.z)) pose.pos.x = nx;
      if (canOccupy(pose.pos.x, nz)) pose.pos.z = nz;

      const targetYaw = Math.atan2(moveX, moveZ);
      let diff = targetYaw - pose.yaw;
      while (diff > Math.PI) diff -= Math.PI * 2;
      while (diff < -Math.PI) diff += Math.PI * 2;
      pose.yaw += diff * Math.min(1, delta * 12);

      walkPhaseRef.current += delta * (keys.has('shift') ? 14 : 9.5);
    }

    if (groupRef.current) {
      groupRef.current.position.copy(pose.pos);
      groupRef.current.rotation.y = pose.yaw;
    }

    // Walk & idle articulated limb animations
    const swing = moving ? Math.sin(walkPhaseRef.current) * 0.55 : 0;
    if (leftLegRef.current) leftLegRef.current.rotation.x = swing;
    if (rightLegRef.current) rightLegRef.current.rotation.x = -swing;
    if (leftArmRef.current) leftArmRef.current.rotation.x = -swing * 0.7;
    if (rightArmRef.current) rightArmRef.current.rotation.x = moving ? swing * 0.45 : -0.35; // Holds tablet when idle
    if (bodyRef.current) {
      bodyRef.current.position.y = moving
        ? Math.abs(Math.sin(walkPhaseRef.current)) * 0.045
        : Math.sin(state.clock.elapsedTime * 2.2) * 0.012;
    }

    // Detect nearby robot for inspection highlight
    let closest: Robot | null = null;
    let closestDist = 3.4;
    for (const r of robots) {
      const [rx, rz] = gridToWorld(r.row, r.col, rows, cols);
      const d = Math.hypot(rx - pose.pos.x, rz - pose.pos.z);
      if (d < closestDist) {
        closestDist = d;
        closest = r;
      }
    }
    const nextId = closest ? closest.id : null;
    if (nextId !== lastNearbyRef.current) {
      lastNearbyRef.current = nextId;
      setNearbyLabel(closest ? `Inspecting ${closest.id} · ${closest.state}` : null);
      onNearbyRobotChange?.(nextId);
    }
  });

  return (
    <group ref={groupRef}>
      {/* Ground contact shadow & manager beacon ring */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.032, 0]}>
        <ringGeometry args={[0.42, 0.52, 24]} />
        <meshBasicMaterial color="#38bdf8" transparent opacity={0.6} />
      </mesh>

      <group ref={bodyRef}>
        {/* Left Leg (jeans + safety boot) */}
        <mesh ref={leftLegRef} position={[-0.12, 0.48, 0]} castShadow>
          <boxGeometry args={[0.17, 0.76, 0.19]} />
          <meshStandardMaterial color="#1e3a5f" roughness={0.85} />
        </mesh>
        <mesh position={[-0.12, 0.08, 0.03]} castShadow>
          <boxGeometry args={[0.18, 0.14, 0.28]} />
          <meshStandardMaterial color="#3b2f2f" roughness={0.8} />
        </mesh>

        {/* Right Leg */}
        <mesh ref={rightLegRef} position={[0.12, 0.48, 0]} castShadow>
          <boxGeometry args={[0.17, 0.76, 0.19]} />
          <meshStandardMaterial color="#1e3a5f" roughness={0.85} />
        </mesh>
        <mesh position={[0.12, 0.08, 0.03]} castShadow>
          <boxGeometry args={[0.18, 0.14, 0.28]} />
          <meshStandardMaterial color="#3b2f2f" roughness={0.8} />
        </mesh>

        {/* Torso — navy shirt under hi-vis reflective safety vest */}
        <mesh position={[0, 1.12, 0]} castShadow>
          <boxGeometry args={[0.46, 0.58, 0.26]} />
          <meshStandardMaterial color="#d9f99d" roughness={0.55} emissive="#a3e635" emissiveIntensity={0.18} />
        </mesh>
        {/* Reflective silver safety vest stripes */}
        <mesh position={[0, 1.0, 0.135]}>
          <boxGeometry args={[0.47, 0.06, 0.015]} />
          <meshStandardMaterial color="#f8fafc" metalness={0.85} roughness={0.2} />
        </mesh>
        <mesh position={[0, 1.2, 0.135]}>
          <boxGeometry args={[0.47, 0.06, 0.015]} />
          <meshStandardMaterial color="#f8fafc" metalness={0.85} roughness={0.2} />
        </mesh>
        <mesh position={[0, 1.0, -0.135]}>
          <boxGeometry args={[0.47, 0.06, 0.015]} />
          <meshStandardMaterial color="#f8fafc" metalness={0.85} roughness={0.2} />
        </mesh>

        {/* Left Arm */}
        <mesh ref={leftArmRef} position={[-0.31, 1.1, 0]} castShadow>
          <boxGeometry args={[0.13, 0.54, 0.14]} />
          <meshStandardMaterial color="#1e293b" roughness={0.8} />
        </mesh>

        {/* Right Arm + Supervisor tablet */}
        <group ref={rightArmRef} position={[0.31, 1.1, 0]}>
          <mesh castShadow>
            <boxGeometry args={[0.13, 0.54, 0.14]} />
            <meshStandardMaterial color="#1e293b" roughness={0.8} />
          </mesh>
          <mesh position={[-0.06, -0.22, 0.22]} rotation={[-0.5, 0, 0]} castShadow>
            <boxGeometry args={[0.24, 0.03, 0.32]} />
            <meshStandardMaterial color="#0ea5e9" emissive="#0284c7" emissiveIntensity={0.4} roughness={0.25} />
          </mesh>
        </group>

        {/* Neck & Head */}
        <mesh position={[0, 1.47, 0]} castShadow>
          <cylinderGeometry args={[0.075, 0.085, 0.12, 12]} />
          <meshStandardMaterial color="#e0b899" roughness={0.75} />
        </mesh>
        <mesh position={[0, 1.62, 0]} castShadow>
          <sphereGeometry args={[0.155, 16, 16]} />
          <meshStandardMaterial color="#e0b899" roughness={0.7} />
        </mesh>

        {/* Industrial yellow hard-hat safety helmet */}
        <mesh position={[0, 1.71, 0]} castShadow>
          <sphereGeometry args={[0.175, 18, 12, 0, Math.PI * 2, 0, Math.PI / 1.85]} />
          <meshStandardMaterial color="#facc15" roughness={0.28} metalness={0.18} />
        </mesh>
        <mesh position={[0, 1.68, 0.05]} rotation={[0.08, 0, 0]} castShadow>
          <cylinderGeometry args={[0.18, 0.21, 0.03, 18]} />
          <meshStandardMaterial color="#eab308" roughness={0.32} metalness={0.15} />
        </mesh>

        {/* Manager label badge */}
        <Html position={[0, 2.08, 0]} center distanceFactor={20} zIndexRange={[18, 0]}>
          <div className="pointer-events-none whitespace-nowrap rounded-md border border-lime-400/70 bg-slate-950/88 px-2 py-0.5 font-mono text-[10px] font-semibold text-lime-200 shadow-lg">
            MANAGER {nearbyLabel ? `· ${nearbyLabel}` : ''}
          </div>
        </Html>
      </group>
    </group>
  );
};
