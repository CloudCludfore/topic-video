// s01 (0–6): bờ hồ sáng sớm. Tũn ngồi đầu cầu gỗ câu cá, dây câu xuống mặt nước (vòng gợn lan ra quanh phao).
// ~3.5 s quay sang camera, nói vui một câu. Camera: lượn cung chậm, thấp sát mặt nước từ phía hồ vào cận trung Tũn;
// nước chiếm 1/3 dưới khung (phản chiếu Tũn + cây), lấy nét vào Tũn, hàng cây xa nhoè bokeh. Dọc 9:16.
import { CINE_LAKE, CineActor, CineLakeside, FishingRod, R, type Look } from "@robo3d";

const TUN: Look = {
  skin: "#f7d21e", shirt: "#1f3a5f", pants: "#34509e", shoes: "#e84a3c", trim: "#eef2f8", belt: "#6b4022",
  badge: true, hair: "spiky", hairColor: "#e8a91a", hairLight: "#ffe066", headScale: 1.28, face: "happy",
};
const [px, py, pz] = CINE_LAKE.pierEnd;
const BOB: [number, number] = [px - 3.2, py - 3.6];
const HEAD: [number, number, number] = [px, py, pz + 2.3];

export default {
  a: 0,
  b: 6,
  cam: {
    path: [
      { at: 0, p: [px + 7.5, py - 9.5, pz - 0.35], g: [px - 0.6, py, pz + 1.7], lens: 36 },
      { at: 1, p: [px + 4.2, py - 7.0, pz - 0.1], g: [px - 0.2, py, pz + 1.9], lens: 50, ease: "inOut" },
    ],
    ease: "linear",
    handheld: 0.2,
    focus: HEAD,
    aperture: 1.3,
  },
  render: (t: number) => (
    <>
      <CineLakeside t={t} wind={0.55} mist={1} shafts={1} rings={[BOB]} />
      <FishingRod t={t} from={[px - 0.35, py - 0.7, pz + 1.25]} tip={[px - 2.6, py - 2.9, pz + 3.4]} bob={BOB} />
      <CineActor
        name="Tũn" style="roblox" look={TUN} scale={0.8} t={t} at={[px, py]} rotz={-35} sit={pz}
        act={[
          { do: "pose", from: 0, to: 3.4, pose: { armR: [R(-62), 0, R(8)], armL: [R(-55), 0, R(-10)], head: [R(8), 0, 0] } },
          { do: "turn", from: 3.3, to: 3.9, rotz: 25 },
          { do: "talk", from: 3.9, to: 5.7 },
          { do: "pose", from: 4.0, to: 5.6, pose: { head: [0, R(-6), R(8)] } },
        ]}
      />
    </>
  ),
};
