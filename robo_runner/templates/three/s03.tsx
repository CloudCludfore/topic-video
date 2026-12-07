// Shot mẫu s03 (4.00–6.00 s): đêm — đèn bàn ấm, Bố ngủ gục trên bàn, "Zzz"; camera lượn vòng (orbit).
import { B, Notebook, NightLights, R, Room, Stool, Table, Zzz } from "@robo3d";
import { Dad } from "./cast";

export default {
  a: 4.0,
  b: 6.0,
  // orbit: quanh điểm c, bán kính r, góc a0 → a1 độ (0 = phía -Y), cao z0 → z1; g0/g1 vẫn là điểm nhìn
  cam: { p0: [0, 0, 0], p1: [0, 0, 0], g0: [0, 0.6, 2.4], g1: [0, 0.6, 2.4], lens: 28, orbit: { c: [0, 0.6, 2.4], r: 6.5, a0: -25, a1: 20, z0: 4.6, z1: 4.2 } },
  render: (t: number) => {
    return (
      <>
        <NightLights lamps={[{ at: B(1.0, 0.2, 2.8), power: 55, color: "#fff0b8", shadow: true }, { at: B(0, -4, 6), power: 22 }]} />
        <Room hx={9} hy={8} h={7.5} wall="#f2e2c4" floor="#8a6440" />
        <Table at={[0, 0]} />
        <Stool at={[0, 1.2]} />
        {/* ngủ gục: vẫn thở nhẹ (t), gật gù một cái lúc 5 s */}
        <Dad t={t} at={[0, 1.15]} sit={0.8} face="sleep" pose={{ torso: [R(45), 0, 0], armL: [R(-95), 0, R(-10)], armR: [R(-95), 0, R(10)] }} act={[{ do: "nod", from: 4.9, to: 5.4 }]} />
        <Notebook pos={B(0.4, -0.2, 1.62)} open />
        <Zzz t={t} pos={B(0.6, 0.4, 3.6)} size={0.8} />
      </>
    );
  },
};
