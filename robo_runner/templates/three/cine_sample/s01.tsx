// s01 (0–6): phòng khách buổi sáng. Tũn ngồi sofa (chỗ trái, trong nắng), thấy camera, vẫy tay (0.8–2.0 s), rồi nói
// vui (2.4–5.4 s), đầu hơi nghiêng. Tách trà bốc hơi trên bàn; rèm lay gió; tia nắng + bụi xiên qua phòng xuống thảm.
// Camera: đẩy chậm từ trung-rộng (sofa + cửa sổ + tia nắng) vào cận trung Tũn, cầm tay thở nhẹ. Dọc 9:16.
import { CINE_LIVING, CINE_TEA, CineActor, CineLivingRoom, CineSteam, Curtain, Dust, LightShafts, R, type Look } from "@robo3d";

const TUN: Look = {
  skin: "#f7d21e", shirt: "#1f3a5f", pants: "#34509e", shoes: "#e84a3c", trim: "#eef2f8", belt: "#6b4022",
  badge: true, hair: "spiky", hairColor: "#e8a91a", hairLight: "#ffe066", headScale: 1.28, face: "happy",
};
const W = CINE_LIVING.window;
const ROD = CINE_LIVING.curtainRod;
const [sx, sy, sz] = CINE_LIVING.seats.L;

export default {
  a: 0,
  b: 6,
  cam: {
    path: [
      { at: 0, p: [2.8, -3.6, 3.7], g: [-3.6, 4.4, 2.5], lens: 34 },
      { at: 1, p: [0.2, 0.4, 3.8], g: [-1.9, 6.2, 2.9], lens: 60, ease: "inOut" },
    ],
    ease: "linear",
    handheld: 0.35,
  },
  render: (t: number) => (
    <>
      <CineLivingRoom t={t} hour="morning" wind={1} />
      <Curtain t={t} at={[ROD.x, ROD.y, ROD.z]} width={ROD.len} height={ROD.hangZ - 0.1} open={0.75} hour="morning" wind={1.3} />
      <LightShafts t={t} hour="morning" intensity={0.22} />
      <Dust t={t} hour="morning" />
      <CineSteam t={t} at={CINE_TEA} height={1.5} width={0.42} opacity={0.7} />
      <CineActor
        name="Tũn" style="toon" look={TUN} scale={0.8} t={t} at={[sx, sy]} rotz={24} sit={sz}
        act={[
          { do: "wave", from: 0.8, to: 2.0 },
          { do: "talk", from: 2.4, to: 5.4 },
          { do: "pose", from: 2.6, to: 5.2, pose: { head: [0, R(-6), R(9)] } },
        ]}
      />
    </>
  ),
};
