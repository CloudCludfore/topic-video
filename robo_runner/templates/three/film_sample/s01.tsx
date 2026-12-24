// Mẫu renderer "film", loại 1 — bối cảnh nướng sẵn: một <FilmSet> + nhân vật, không thêm đèn/tường/sàn.
// Mẹ đứng bếp quay ra nói, Con chạy từ cửa vào vẫy tay. (Chỉ mẫu định dạng, không dùng lại câu chuyện.)
import { FilmSet, filmSpot, frameGroup, safeCam, type Shot } from "@robo3d";
import { Dad, Kid } from "./cast";

const ROOM = { ceil: 7.8, bounds: [-8.8, 8.6, -5.4, 2.6] as [number, number, number, number] }; // chép từ API3D.md

const shot: Shot = {
  a: 0,
  b: 4,
  // người lớn ở chỗ "bep_ga", trẻ dừng ở (-3.1, 0.3); camera luôn ở trong phòng
  cam: safeCam(frameGroup([[-1.3, 2.2], [-3.1, 0.3]], { h: [4.9, 3.9], fill: 0.56, lens: 28, maxDist: 6.8, from: 15, push: 0.03 }), ROOM),
  render: (t) => (
    <>
      {/* keyAt: ngực–mặt nhân vật chính của shot */}
      <FilmSet name="bep_viet" keyAt={[-1.6, 1.6, 3.2]} />
      <Dad t={t} {...filmSpot("bep_viet", "bep_ga")} act={[{ do: "turn", from: 0.8, to: 1.5, rotz: -20 }, { do: "talk", from: 1.6, to: 3.8 }]} />
      <Kid
        t={t}
        at={[-11, -0.3]}
        rotz={90}
        face="laugh"
        act={[
          { do: "run", from: 0, to: 1.7, path: [[-9.6, -0.3], [-6, -0.2], [-3.1, 0.3]] },
          { do: "turn", from: 1.7, to: 2.1, rotz: 40 },
          { do: "wave", from: 2.2, to: 3.6 },
        ]}
      />
    </>
  ),
};
export default shot;
