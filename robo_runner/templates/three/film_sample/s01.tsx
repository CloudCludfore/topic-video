// Mẫu renderer "film", loại 1 — bối cảnh nướng sẵn: một <FilmSet> + nhân vật, không thêm đèn/tường/sàn.
// Mẹ đứng bếp quay ra nói, Con chạy từ cửa vào vẫy tay. (Chỉ mẫu định dạng, không dùng lại câu chuyện.)
import { FilmSet, filmCam, filmSpot, type Shot } from "@robo3d";
import { Dad, Kid } from "./cast";

const shot: Shot = {
  a: 0,
  b: 4,
  // người lớn ở chỗ "bep_ga", trẻ dừng ở (-3.1, 0.3); máy tự chọn góc gần nhất thấy cả hai mặt, ít trần/sàn trống
  cam: filmCam("bep_viet", [{ at: [-1.3, 2.2], h: 4.9, rotz: -20 }, { at: [-3.1, 0.3], h: 3.9, rotz: 40 }], { from: 15 }),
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
