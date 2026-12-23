import React, { useEffect, useRef } from 'react';
import { useFrame, useThree } from '@react-three/fiber';
import { OrbitControls } from '@react-three/drei';
import * as THREE from 'three';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import type { CameraMode } from '../../types/warehouse';

interface Props {
  mode: CameraMode;
  selectedRobotId: string | null;
  managerPoseRef: React.MutableRefObject<{ pos: THREE.Vector3; yaw: number }>;
  robotWorldPositionsRef: React.MutableRefObject<Record<string, THREE.Vector3>>;
}

export const CameraController: React.FC<Props> = ({
  mode,
  selectedRobotId,
  managerPoseRef,
  robotWorldPositionsRef,
}) => {
  const { camera } = useThree();
  const controlsRef = useRef<OrbitControlsImpl | null>(null);
  const desiredPos = useRef(new THREE.Vector3(0, 26, 20));
  const desiredTarget = useRef(new THREE.Vector3(0, 0, 0));

  useEffect(() => {
    if (mode === 'overhead') {
      desiredPos.current.set(0, 28, 17);
      desiredTarget.current.set(0, 0, 0);
      camera.position.copy(desiredPos.current);
      if (controlsRef.current) {
        controlsRef.current.target.copy(desiredTarget.current);
        controlsRef.current.update();
      }
    } else if (mode === 'free') {
      desiredPos.current.set(18, 14, 18);
      desiredTarget.current.set(0, 1, 0);
      camera.position.copy(desiredPos.current);
      if (controlsRef.current) {
        controlsRef.current.target.copy(desiredTarget.current);
        controlsRef.current.update();
      }
    }
  }, [mode, camera]);

  useFrame((_, rawDelta) => {
    const delta = Math.min(rawDelta, 0.08);
    const controls = controlsRef.current;

    if (mode === 'manager') {
      const { pos, yaw } = managerPoseRef.current;
      // Smooth third-person chase camera behind the manager
      const backX = pos.x - Math.sin(yaw) * 6.2;
      const backZ = pos.z - Math.cos(yaw) * 6.2;
      desiredPos.current.set(backX, 4.2, backZ);
      desiredTarget.current.set(pos.x, 1.35, pos.z);
      camera.position.lerp(desiredPos.current, 1 - Math.exp(-delta * 5));
      if (controls) {
        controls.target.lerp(desiredTarget.current, 1 - Math.exp(-delta * 7));
        controls.update();
      }
    } else if (mode === 'follow') {
      const targetId = selectedRobotId || 'R1';
      const rPos = robotWorldPositionsRef.current[targetId];
      if (rPos) {
        desiredPos.current.set(rPos.x + 4.8, 5.4, rPos.z + 6.4);
        desiredTarget.current.set(rPos.x, 0.6, rPos.z);
        camera.position.lerp(desiredPos.current, 1 - Math.exp(-delta * 4.5));
        if (controls) {
          controls.target.lerp(desiredTarget.current, 1 - Math.exp(-delta * 6.5));
          controls.update();
        }
      }
    }
  });

  return (
    <OrbitControls
      ref={controlsRef}
      makeDefault
      enableDamping
      dampingFactor={0.07}
      maxPolarAngle={Math.PI / 2.08}
      minDistance={3.2}
      maxDistance={52}
      enablePan
      enableRotate
      enableZoom
    />
  );
};
