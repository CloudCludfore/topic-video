// s02 (6–12): như s01 nhưng nhân vật giữ thiết kế Roblox (CineActor style="roblox"). Tũn ngồi chỗ trái vẫy tay rồi nói;
// Mẹ ngồi chỗ phải, quay sang nhìn Tũn. Camera giống s01 (đường đi tương đối theo shot).
import { CINE_LIVING, CINE_TEA, CineActor, CineLivingRoom, CineSteam, Curtain, Dust, LightShafts, R, type Look } from "@robo3d";

const TUN: Look = {
  skin: "#f7d21e", shirt: "#1f3a5f", pants: "#34509e", shoes: "#e84a3c", trim: "#eef2f8", belt: "#6b4022",
  badge: true, hair: "spiky", hairColor: "#e8a91a", hairLight: "#ffe066", headScale: 1.28, face: "happy",
};
const ME: Look = {
  skin: "#f7d21e", shirt: "#ff8fc0", pants: "#ff8fc0", shoes: "#c2185b",
  hair: "short", hairColor: "#7a4a2a", trim: "#ffffff", face: "smile",
};
const W = CINE_LIVING.window;
const ROD = CINE_LIVING.curtainRod;
const [sx, sy, sz] = CINE_LIVING.seats.L;
const [mx, my, mz] = CINE_LIVING.seats.R;
const O = 6; // shot bắt đầu ở 6 s: mọi act cộng O
void W;

export default {
  a: 6,
  b: 12,
  cam: {
    path: [
      // from the right so the tea steam (cup at ≈[-0.7,3.25]) stays left of Tũn, never across the actors
      { at: 0, p: [5.5, -1.0, 3.8], g: [-0.9, 6.0, 2.6], lens: 30 },
      // end more frontal + further back: Mẹ no longer dominates/occludes Tũn; steam (≈142°) stays just left of Tũn (≤139°)
      { at: 1, p: [3.0, 0.4, 3.8], g: [-0.45, 6.1, 2.7], lens: 36, ease: "inOut" },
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
        style="roblox" name="Tũn" look={TUN} scale={0.8} t={t} at={[sx, sy]} rotz={24} sit={sz}
        act={[
          { do: "wave", from: O + 0.8, to: O + 2.0 },
          { do: "talk", from: O + 2.4, to: O + 5.4 },
          { do: "pose", from: O + 2.6, to: O + 5.2, pose: { head: [0, R(-6), R(9)] } },
        ]}
      />
      <CineActor
        style="roblox" name="Mẹ" look={ME} scale={1} t={t} at={[mx, my]} rotz={-28} sit={mz}
        act={[{ do: "pose", from: O + 2.2, to: O + 5.6, pose: { head: [0, R(18), 0] } }]}
      />
    </>
  ),
};
