import React, { useRef } from 'react';
import { Canvas } from '@react-three/fiber';
import * as THREE from 'three';
import type { CameraMode, ObstacleType, WarehouseStateSnapshot } from '../../types/warehouse';
import { WarehouseInterior } from './WarehouseInterior';
import { StorageRacks } from './StorageRacks';
import { Obstacles } from './Obstacles';
import { AutonomousRobots } from './AutonomousRobots';
import { ManagerAvatar } from './ManagerAvatar';
import { CameraController } from './CameraController';

interface Props {
  snapshot: WarehouseStateSnapshot;
  cameraMode: CameraMode;
  selectedRobotId: string | null;
  onSelectRobot: (id: string) => void;
  placeMode: boolean;
  placeObstacleType: ObstacleType;
  onPlaceObstacle: (row: number, col: number, type: ObstacleType) => void;
  onRemoveObstacle: (row: number, col: number) => void;
  onNearbyRobotChange?: (id: string | null) => void;
}

export const WarehouseScene: React.FC<Props> = ({
  snapshot,
  cameraMode,
  selectedRobotId,
  onSelectRobot,
  placeMode,
  placeObstacleType,
  onPlaceObstacle,
  onRemoveObstacle,
  onNearbyRobotChange,
}) => {
  const managerPoseRef = useRef<{ pos: THREE.Vector3; yaw: number }>({
    pos: new THREE.Vector3(0, 0, 10),
    yaw: Math.PI,
  });
  const robotWorldPositionsRef = useRef<Record<string, THREE.Vector3>>({});

  return (
    <div className="relative h-full w-full select-none bg-[#06090f]">
      <Canvas
        shadows
        dpr={[1, 2]}
        camera={{ position: [0, 28, 17], fov: 44, near: 0.2, far: 160 }}
        gl={{ antialias: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.12 }}
      >
        <color attach="background" args={['#080d16']} />
        <fog attach="fog" args={['#080d16', 38, 86]} />

        {/* Industrial high-bay lighting rig */}
        <ambientLight intensity={0.42} color="#cbd5e1" />
        <hemisphereLight args={['#bae6fd', '#1e293b', 0.58]} />
        <directionalLight
          position={[18, 28, 16]}
          intensity={1.35}
          color="#f8fafc"
          castShadow
          shadow-mapSize-width={2048}
          shadow-mapSize-height={2048}
          shadow-camera-left={-22}
          shadow-camera-right={22}
          shadow-camera-top={20}
          shadow-camera-bottom={-20}
          shadow-camera-near={2}
          shadow-camera-far={75}
          shadow-bias={-0.0005}
        />
        <pointLight position={[0, 8, 0]} intensity={0.9} distance={34} color="#fef3c7" />
        <pointLight position={[-12, 6, -8]} intensity={0.55} distance={26} color="#bae6fd" />
        <pointLight position={[12, 6, 8]} intensity={0.55} distance={26} color="#bae6fd" />

        <WarehouseInterior
          rows={snapshot.rows}
          cols={snapshot.cols}
          stations={snapshot.stations}
          aisleLabels={snapshot.aisle_labels}
          parcels={snapshot.parcels}
          placeMode={placeMode}
          onFloorClick={
            placeMode ? (row, col) => onPlaceObstacle(row, col, placeObstacleType) : undefined
          }
        />

        <StorageRacks obstacles={snapshot.obstacles} rows={snapshot.rows} cols={snapshot.cols} />

        <Obstacles
          obstacles={snapshot.obstacles}
          rows={snapshot.rows}
          cols={snapshot.cols}
          onRemoveObstacle={onRemoveObstacle}
        />

        <AutonomousRobots
          robots={snapshot.robots}
          rows={snapshot.rows}
          cols={snapshot.cols}
          selectedRobotId={selectedRobotId}
          onSelectRobot={onSelectRobot}
          robotWorldPositionsRef={robotWorldPositionsRef}
        />

        <ManagerAvatar
          rows={snapshot.rows}
          cols={snapshot.cols}
          obstacles={snapshot.obstacles}
          robots={snapshot.robots}
          managerPoseRef={managerPoseRef}
          onNearbyRobotChange={onNearbyRobotChange}
        />

        <CameraController
          mode={cameraMode}
          selectedRobotId={selectedRobotId}
          managerPoseRef={managerPoseRef}
          robotWorldPositionsRef={robotWorldPositionsRef}
        />
      </Canvas>
    </div>
  );
};
