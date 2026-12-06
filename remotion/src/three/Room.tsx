// Phòng khách ấm (tường be, sàn gỗ, sofa, bàn, cửa sổ, lịch "12") — toàn bộ dựng bằng code.
import { Box, R, plastic, rng, useCanvasTexture } from "./lib/kit";

const WoodFloor = () => {
  const tex = useCanvasTexture(
    1024,
    1024,
    (c) => {
      const rand = rng(7);
      const rows = 8;
      const h = 1024 / rows;
      for (let i = 0; i < rows; i++) {
        let x = -rand() * 400;
        while (x < 1024) {
          const w = 300 + rand() * 260;
          const l = 52 + rand() * 10;
          c.fillStyle = `hsl(28, 46%, ${l}%)`;
          c.fillRect(x, i * h, w, h);
          // vân gỗ mảnh
          c.strokeStyle = "rgba(90,50,20,0.12)";
          c.lineWidth = 2;
          for (let k = 0; k < 5; k++) {
            const y = i * h + 10 + rand() * (h - 20);
            c.beginPath();
            c.moveTo(x, y);
            c.bezierCurveTo(x + w * 0.3, y + 6, x + w * 0.6, y - 6, x + w, y + 2);
            c.stroke();
          }
          c.fillStyle = "rgba(60,30,10,0.55)";
          c.fillRect(x, i * h, 3, h);
          x += w;
        }
        c.fillStyle = "rgba(60,30,10,0.5)";
        c.fillRect(0, i * h, 1024, 3);
      }
    },
    [3, 3],
  );
  return (
    <mesh rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
      <planeGeometry args={[24, 24]} />
      <meshStandardMaterial map={tex} roughness={0.55} />
    </mesh>
  );
};

const Calendar = () => {
  const tex = useCanvasTexture(256, 320, (c) => {
    c.fillStyle = "#ffffff";
    c.fillRect(0, 0, 256, 320);
    c.fillStyle = "#e04a3c";
    c.fillRect(0, 0, 256, 80);
    c.fillStyle = "#1d1d22";
    c.font = "bold 150px Arial";
    c.textAlign = "center";
    c.textBaseline = "middle";
    c.fillText("12", 128, 205);
  });
  return (
    <mesh position={[2.6, 5.6, -5.94]} receiveShadow>
      <planeGeometry args={[1.2, 1.5]} />
      <meshStandardMaterial map={tex} roughness={0.7} />
    </mesh>
  );
};

const Window = () => {
  const sky = useCanvasTexture(128, 256, (c) => {
    const g = c.createLinearGradient(0, 0, 0, 256);
    g.addColorStop(0, "#7fc4ff");
    g.addColorStop(1, "#d8f0ff");
    c.fillStyle = g;
    c.fillRect(0, 0, 128, 256);
    c.fillStyle = "rgba(255,255,255,0.9)";
    for (const [x, y, r] of [[30, 70, 16], [50, 64, 20], [72, 72, 14], [88, 150, 12], [104, 146, 16]]) {
      c.beginPath();
      c.arc(x, y, r, 0, Math.PI * 2);
      c.fill();
    }
  });
  const frame = plastic("#fbf7ef", 0.4);
  return (
    <group position={[-2.6, 5, -5.95]}>
      <mesh position={[0, 0, 0.01]}>
        <planeGeometry args={[2.4, 3]} />
        <meshBasicMaterial map={sky} toneMapped={false} />
      </mesh>
      <Box size={[2.7, 0.18, 0.2]} pos={[0, 1.55, 0.08]} mat={frame} r={0.03} />
      <Box size={[2.9, 0.22, 0.4]} pos={[0, -1.56, 0.15]} mat={frame} r={0.03} />
      <Box size={[0.18, 3.1, 0.2]} pos={[-1.27, 0, 0.08]} mat={frame} r={0.03} />
      <Box size={[0.18, 3.1, 0.2]} pos={[1.27, 0, 0.08]} mat={frame} r={0.03} />
      <Box size={[0.1, 3, 0.12]} pos={[0, 0, 0.08]} mat={frame} r={0.02} />
      <Box size={[2.5, 0.1, 0.12]} pos={[0, 0.3, 0.08]} mat={frame} r={0.02} />
    </group>
  );
};

const Sofa = () => {
  const fab = plastic("#3fa7a0", 0.85);
  const fab2 = plastic("#368f89", 0.85);
  return (
    <group position={[-4.2, 0, -3.2]} rotation={[0, R(28), 0]}>
      <Box size={[4.2, 1.1, 1.9]} pos={[0, 0.75, 0]} mat={fab2} r={0.18} />
      <Box size={[4.2, 1.6, 0.5]} pos={[0, 1.75, -0.7]} mat={fab} r={0.2} />
      <Box size={[0.55, 1.5, 1.9]} pos={[-2.1, 1.05, 0]} mat={fab} r={0.2} />
      <Box size={[0.55, 1.5, 1.9]} pos={[2.1, 1.05, 0]} mat={fab} r={0.2} />
      <Box size={[1.9, 0.38, 1.4]} pos={[-0.97, 1.42, 0.15]} mat={fab} r={0.16} />
      <Box size={[1.9, 0.38, 1.4]} pos={[0.97, 1.42, 0.15]} mat={fab} r={0.16} />
      <Box size={[0.9, 0.9, 0.3]} pos={[1.4, 1.95, -0.3]} rot={[R(-12), R(-10), R(8)]} color="#ffcf4a" r={0.14} />
    </group>
  );
};

const Table = () => {
  const wood = plastic("#a8703f", 0.55);
  return (
    <group position={[3.8, 0, -2.4]} rotation={[0, R(-20), 0]}>
      <Box size={[2.4, 0.18, 1.4]} pos={[0, 1.2, 0]} mat={wood} r={0.05} />
      {[[-1, -0.55], [1, -0.55], [-1, 0.55], [1, 0.55]].map(([x, z], i) => (
        <Box key={i} size={[0.16, 1.12, 0.16]} pos={[x, 0.56, z]} mat={wood} r={0.03} />
      ))}
      <mesh position={[-0.5, 1.5, 0]} castShadow>
        <cylinderGeometry args={[0.2, 0.17, 0.42, 20]} />
        <meshStandardMaterial color="#ffffff" roughness={0.3} />
      </mesh>
      <Box size={[0.9, 0.12, 0.65]} pos={[0.45, 1.35, 0.1]} rot={[0, R(15), 0]} color="#e04a3c" r={0.02} />
    </group>
  );
};

const Plant = () => (
  <group position={[5.2, 0, -4.8]}>
    <mesh position={[0, 0.55, 0]} castShadow receiveShadow>
      <cylinderGeometry args={[0.55, 0.42, 1.1, 24]} />
      <meshStandardMaterial color="#d9774b" roughness={0.7} />
    </mesh>
    {[[0, 1.9, 0, 0.8], [-0.4, 2.5, 0.1, 0.6], [0.35, 2.7, -0.1, 0.55], [0, 3.2, 0, 0.45]].map(([x, y, z, r], i) => (
      <mesh key={i} position={[x, y, z]} castShadow>
        <icosahedronGeometry args={[r, 0]} />
        <meshStandardMaterial color={i % 2 ? "#4caf50" : "#3d9443"} roughness={0.7} flatShading />
      </mesh>
    ))}
  </group>
);

export const Room = () => {
  const wall = plastic("#f1e3cc", 0.9);
  const base = plastic("#8a5a34", 0.6);
  return (
    <group>
      <WoodFloor />
      {/* tường sau + tường trái, có chân tường gỗ */}
      <mesh position={[0, 6, -6]} receiveShadow material={wall}>
        <planeGeometry args={[24, 12]} />
      </mesh>
      <mesh position={[-8, 6, 0]} rotation={[0, Math.PI / 2, 0]} receiveShadow material={wall}>
        <planeGeometry args={[24, 12]} />
      </mesh>
      <Box size={[24, 0.4, 0.12]} pos={[0, 0.2, -5.94]} mat={base} r={0.02} />
      <Box size={[0.12, 0.4, 24]} pos={[-7.94, 0.2, 0]} mat={base} r={0.02} />
      <Window />
      <Calendar />
      {/* thảm tròn */}
      <mesh position={[0, 0.02, 0.4]} receiveShadow>
        <cylinderGeometry args={[3.4, 3.4, 0.04, 48]} />
        <meshStandardMaterial color="#e9a3b8" roughness={0.95} />
      </mesh>
      <mesh position={[0, 0.045, 0.4]} receiveShadow>
        <cylinderGeometry args={[2.6, 2.6, 0.02, 48]} />
        <meshStandardMaterial color="#f6c9d6" roughness={0.95} />
      </mesh>
      <Sofa />
      <Table />
      <Plant />
      {/* vợt cầu lông dựng góc */}
      {[0, 1].map((i) => (
        <group key={i} position={[-7.3 + i * 0.35, 0, -5.4]} rotation={[R(-12), 0, R(8 - i * 14)]}>
          <Box size={[0.08, 1.6, 0.08]} pos={[0, 0.8, 0]} color="#333333" r={0.02} />
          <mesh position={[0, 2.05, 0]} castShadow>
            <torusGeometry args={[0.42, 0.05, 8, 28]} />
            <meshStandardMaterial color={i ? "#e04a3c" : "#2f6fe0"} roughness={0.4} />
          </mesh>
        </group>
      ))}
    </group>
  );
};
