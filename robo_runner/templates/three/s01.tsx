// Shot mẫu s01 (0.00–2.10 s): phòng khách ban ngày, Con đứng trên ghế với tới công tắc, Bố chạy vào.
// Quy tắc: export default { a, b, cam, render } — a/b là SỐ (giây tuyệt đối); mọi chuyển động tính từ t.
// Diễn xuất: mọi vai nhận t={t}; di chuyển / động tác nằm trong act (tự trộn vào–ra mượt), không tự viết sin cho chân.
import { B, DayLights, Label, R, Room, Sofa, Stool, WindowPane } from "@robo3d";
import { Dad, Kid } from "./cast";

export default {
  a: 0,
  b: 2.1,
  cam: { p0: [0.6, -7.0, 4.2], p1: [0.2, -6.2, 4.0], g0: [0, 1.5, 2.8], g1: [0, 1.5, 2.8], lens: 24 },
  render: (t: number) => {
    return (
      <>
        <DayLights />
        <Room hx={9} hy={8} h={7.5} wall="#fff0c8" floor="wood" />
        <WindowPane size={[3, 2.5]} pos={B(8.85, 1, 3.8)} rot={[0, -Math.PI / 2, 0]} />
        <Sofa at={[-4, 5]} color="#3fa7a0" />
        <group position={B(1.5, 7.9, 4.2)}>
          <Label lines={["ĐÈN"]} size={[1.2, 0.5]} opts={{ size: 140, color: "#1d1d22", bg: "#ffffff" }} />
        </group>
        <Stool at={[1.5, 6.6]} h={1.2} />
        {/* Con đứng trên ghế, với tay lên công tắc (tư thế nền) + nhón người */}
        <Kid t={t} at={[1.5, 6.6, 1.2]} rotz={180} pose={{ armR: [R(-165), 0, 0], head: [R(-15), 0, 0] }} act={[{ do: "jump", from: 1.3, height: 0.3 }]} />
        {/* Bố chạy vào theo path rồi quay về phía Con, giật mình */}
        <Dad
          t={t}
          at={[-6, 1]}
          rotz={-60}
          face="shock"
          act={[
            { do: "run", from: 0.3, to: 1.5, path: [[-6, 1], [-1.5, 3]], face: 20 },
            { do: "jolt", from: 1.5, to: 2.1 },
          ]}
        />
      </>
    );
  },
};
